"""Offline tests for the LoRA train slice."""

import json
from dataclasses import replace

import pytest

from sovereign.config import ConfigError, Settings
from sovereign.dataset import synthetic_examples
from sovereign.train import MASK, main, make_collator, make_features, train_lora


class FakeTokenizer:
    """Minimal tokenizer interface used by make_features."""

    eos_token_id = 1
    pad_token_id = 0

    def __call__(self, text, add_special_tokens=False):
        return {"input_ids": [ord(w[0]) % 50 + 2 for w in text.split()]}


def _settings(tmp_path, **kw):
    base = dict(
        data_dir=tmp_path / "data",
        model_dir=tmp_path / "models",
        output_dir=tmp_path / "out",
        subset_size=20, train_size=16, val_size=4, eval_size=5,
        max_seq_len=64, max_context_chars=200, train_limit=8,
        lora_targets=("c_attn", "c_proj"),
    )
    base.update(kw)
    return Settings(**base)


class TestMakeFeatures:
    def test_prompt_masked_answer_kept(self):
        tok = FakeTokenizer()
        ex = synthetic_examples(1, seed=1)[0]
        feats = make_features([ex], tok, max_seq_len=64, max_context_chars=None)
        assert len(feats) == 1
        f = feats[0]
        # prompt part masked, answer (label + eos) trainable
        n_masked = sum(1 for l in f["labels"] if l == MASK)
        n_trainable = sum(1 for l in f["labels"] if l != MASK)
        assert n_trainable >= 2  # label token + eos
        assert n_masked > 0
        assert len(f["input_ids"]) == len(f["labels"])
        assert f["labels"][-1] == tok.eos_token_id

    def test_truncation_to_max_seq_len(self):
        tok = FakeTokenizer()
        exs = synthetic_examples(4, seed=2)
        feats = make_features(exs, tok, max_seq_len=10, max_context_chars=None)
        assert all(len(f["input_ids"]) <= 10 for f in feats)

    def test_oversized_prompt_skipped(self):
        tok = FakeTokenizer()
        ex = synthetic_examples(1, seed=3)[0]
        feats = make_features([ex], tok, max_seq_len=2, max_context_chars=None)
        assert feats == []  # prompt alone fills the tiny window -> nothing trainable


class TestCollator:
    def test_pads_to_longest(self):
        collate = make_collator(pad_token_id=0)
        batch = [
            {"input_ids": [5, 6, 7], "labels": [MASK, 6, 7]},
            {"input_ids": [8], "labels": [8]},
        ]
        out = collate(batch)
        assert out["input_ids"].shape == (2, 3)
        assert out["labels"][1].tolist() == [8, MASK, MASK]
        assert out["attention_mask"][1].tolist() == [1, 0, 0]


def _make_tiny_model_dir(tmp_path):
    """Build a tiny randomly-initialized GPT-2 + word-level tokenizer on disk."""
    from tokenizers import Tokenizer, models, pre_tokenizers
    from transformers import AutoConfig, AutoModelForCausalLM, PreTrainedTokenizerFast

    vocab = {"<pad>": 0, "<eos>": 1, "<unk>": 2}
    tok = Tokenizer(models.WordLevel(vocab=vocab, unk_token="<unk>"))
    tok.pre_tokenizer = pre_tokenizers.Whitespace()
    fast = PreTrainedTokenizerFast(
        tokenizer_object=tok, pad_token="<pad>", eos_token="<eos>", unk_token="<unk>"
    )
    cfg = AutoConfig.for_model(
        "gpt2", vocab_size=64, n_layer=2, n_head=2, n_embd=32, n_positions=128, n_ctx=128
    )
    model = AutoModelForCausalLM.from_config(cfg)
    model_dir = tmp_path / "tiny-model"
    model.save_pretrained(model_dir)
    fast.save_pretrained(model_dir)
    return model_dir


class TestTrainLoraSmoke:
    def test_trains_and_saves_adapter(self, tmp_path):
        model_dir = _make_tiny_model_dir(tmp_path)
        s = _settings(tmp_path, epochs=1.0, batch_size=1, grad_accum=1, max_seq_len=64)
        out_dir = tmp_path / "lora-out"
        summary = train_lora(
            s, synthetic_examples(12, seed=5), out_dir, model_path=model_dir
        )
        adapter = out_dir / "adapter"
        assert (adapter / "adapter_config.json").exists()
        assert any(adapter.glob("adapter_model.*"))
        assert (adapter / "tokenizer_config.json").exists()
        assert summary["train_examples"] == 12
        assert summary["trainable_features"] > 0
        assert summary["train_loss_final"] == summary["train_loss_final"]  # not NaN
        saved = json.loads((out_dir / "train-summary.json").read_text(encoding="utf-8"))
        assert saved["lora_r"] == s.lora_r
        assert saved["model"].endswith("tiny-model")

    def test_no_trainable_features_fails_closed(self, tmp_path):
        model_dir = _make_tiny_model_dir(tmp_path)
        s = _settings(tmp_path, max_seq_len=1)  # window smaller than any prompt+answer
        with pytest.raises(ConfigError):
            train_lora(s, synthetic_examples(4, seed=1), tmp_path / "o", model_path=model_dir)


class TestResume:
    def test_checkpoint_written_and_resume(self, tmp_path):
        model_dir = _make_tiny_model_dir(tmp_path)
        s = _settings(tmp_path, epochs=1.0, batch_size=1, grad_accum=1,
                      max_seq_len=64, save_steps=2)
        out_dir = tmp_path / "lora-resume"
        summary1 = train_lora(s, synthetic_examples(12, seed=5), out_dir, model_path=model_dir)
        assert not summary1["resumed_from_checkpoint"]
        assert any((out_dir / "checkpoints").glob("checkpoint-*")), "checkpoint expected"

        # simulate a killed run: adapter not saved, then re-run -> resumes
        adapter = out_dir / "adapter"
        if adapter.exists():
            import shutil
            shutil.rmtree(adapter)
        summary2 = train_lora(s, synthetic_examples(12, seed=5), out_dir, model_path=model_dir)
        assert summary2["resumed_from_checkpoint"]
        assert (adapter / "adapter_config.json").exists()

    def test_resume_without_checkpoints_trains_fresh(self, tmp_path):
        model_dir = _make_tiny_model_dir(tmp_path)
        s = _settings(tmp_path, epochs=1.0, batch_size=1, grad_accum=1,
                      max_seq_len=64, save_steps=1000, resume=True)
        out_dir = tmp_path / "lora-fresh"
        summary = train_lora(s, synthetic_examples(8, seed=6), out_dir, model_path=model_dir)
        assert summary["resumed_from_checkpoint"] is False
        assert (out_dir / "adapter" / "adapter_config.json").exists()

    def test_resume_disabled_ignores_checkpoints(self, tmp_path):
        model_dir = _make_tiny_model_dir(tmp_path)
        s = _settings(tmp_path, epochs=1.0, batch_size=1, grad_accum=1,
                      max_seq_len=64, save_steps=2, resume=False)
        out_dir = tmp_path / "lora-noresume"
        train_lora(s, synthetic_examples(12, seed=5), out_dir, model_path=model_dir)
        assert any((out_dir / "checkpoints").glob("checkpoint-*"))
        summary = train_lora(s, synthetic_examples(12, seed=5), out_dir, model_path=model_dir)
        assert summary["resumed_from_checkpoint"] is False


class TestTrainCli:
    def test_main_synthetic_tiny(self, tmp_path, monkeypatch, capsys):
        model_dir = _make_tiny_model_dir(tmp_path)
        monkeypatch.setenv("SOVEREIGN_DATA_DIR", str(tmp_path / "data"))
        monkeypatch.setenv("SOVEREIGN_MODEL_DIR", str(tmp_path / "models"))
        monkeypatch.setenv("SOVEREIGN_OUTPUT_DIR", str(tmp_path / "out"))
        monkeypatch.setenv("SOVEREIGN_SUBSET_SIZE", "20")
        monkeypatch.setenv("SOVEREIGN_TRAIN_SIZE", "16")
        monkeypatch.setenv("SOVEREIGN_VAL_SIZE", "4")
        monkeypatch.setenv("SOVEREIGN_EVAL_SIZE", "5")
        monkeypatch.setenv("SOVEREIGN_MAX_SEQ_LEN", "64")
        monkeypatch.setenv("SOVEREIGN_MAX_CONTEXT_CHARS", "200")
        monkeypatch.setenv("SOVEREIGN_LORA_TARGETS", "c_attn,c_proj")
        rc = main([
            "--model-path", str(model_dir),
            "--synthetic", "12",
            "--epochs", "1",
            "--out", str(tmp_path / "cli-out"),
            "--tag", "smoke",
        ])
        assert rc == 0
        out = capsys.readouterr().out
        assert "adapter:" in out and "final loss" in out
        assert (tmp_path / "cli-out" / "adapter" / "adapter_config.json").exists()
