import pytest

from sovereign.config import ConfigError, Settings, load_settings


class TestLoadSettings:
    def test_defaults_are_local_and_sane(self):
        s = load_settings(env={})
        assert s.dataset_id == "qiaojin/PubMedQA"
        assert s.model_id == "Qwen/Qwen3-0.6B"
        assert s.subset_size == 50_000
        assert s.train_size + s.val_size == s.subset_size
        assert s.offline is False
        assert s.data_dir.is_absolute()
        assert s.project_root in s.data_dir.parents or s.data_dir == s.project_root / "data"

    def test_env_overrides(self, tmp_path):
        env = {
            "SOVEREIGN_SUBSET_SIZE": "100",
            "SOVEREIGN_TRAIN_SIZE": "80",
            "SOVEREIGN_VAL_SIZE": "20",
            "SOVEREIGN_EVAL_SIZE": "10",
            "SOVEREIGN_OFFLINE": "1",
            "SOVEREIGN_MODEL_ID": "org/custom-model",
            "SOVEREIGN_DATA_DIR": str(tmp_path / "d"),
            "SOVEREIGN_OUTPUT_DIR": str(tmp_path / "o"),
        }
        s = load_settings(env=env)
        assert s.subset_size == 100 and s.train_size == 80 and s.val_size == 20
        assert s.eval_size == 10
        assert s.offline is True
        assert s.model_id == "org/custom-model"
        assert s.data_dir == tmp_path / "d"

    def test_bad_int_fails_closed(self):
        with pytest.raises(ConfigError):
            load_settings(env={"SOVEREIGN_SUBSET_SIZE": "fifty"})

    def test_non_positive_fails_closed(self):
        with pytest.raises(ConfigError):
            load_settings(env={"SOVEREIGN_SEED": "0"})

    def test_relative_path_fails_closed(self):
        with pytest.raises(ConfigError):
            load_settings(env={"SOVEREIGN_DATA_DIR": "relative/dir"})

    def test_split_mismatch_fails_closed(self):
        with pytest.raises(ConfigError):
            Settings(subset_size=100, train_size=10, val_size=10)

    def test_ensure_dirs(self, tmp_path):
        s = Settings(
            data_dir=tmp_path / "d",
            model_dir=tmp_path / "m",
            output_dir=tmp_path / "o",
            subset_size=10, train_size=8, val_size=2, eval_size=5,
        )
        s.ensure_dirs()
        assert s.data_dir.is_dir() and s.model_dir.is_dir() and s.output_dir.is_dir()
