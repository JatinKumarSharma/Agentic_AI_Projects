"""Model backends behind a small protocol, so the eval harness is backend-agnostic.

- ``DummyBackend``: deterministic, network-free, used by tests and smoke runs.
- ``HFBackend``: real local model via transformers (lazy import). In offline
  mode it only loads from the local model cache and fails closed otherwise.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .config import ConfigError, Settings
from .dataset import LABELS


@dataclass(frozen=True)
class Generation:
    text: str
    completion_tokens: int
    latency_ms: float


class Backend(Protocol):
    name: str

    def answer(self, prompt: str, max_new_tokens: int) -> Generation: ...


class DummyBackend:
    """Deterministic offline stand-in: the label is derived from a SHA-256 of
    the prompt, so runs are reproducible across processes (unlike built-in
    ``hash``, which is salted). Latency is measured for real."""

    name = "dummy"

    def answer(self, prompt: str, max_new_tokens: int) -> Generation:
        started = time.perf_counter()
        digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        label = LABELS[int(digest[:8], 16) % len(LABELS)]
        latency_ms = (time.perf_counter() - started) * 1000.0
        return Generation(text=label, completion_tokens=1, latency_ms=latency_ms)


class HFBackend:
    """Local HuggingFace model, greedy decoding, CPU or GPU.

    ``model_path`` may point at a local directory (downloaded model or a
    trained adapter merged/served from disk). In offline mode only local
    paths are allowed — fail closed, never a network call.
    """

    name = "hf"

    def __init__(self, settings: Settings, model_path: str | Path | None = None,
                 adapter_path: str | Path | None = None, quantized: bool = False) -> None:
        self.settings = settings
        try:
            import torch  # noqa: F401
            from transformers import AutoModelForCausalLM, AutoTokenizer
        except ImportError as exc:
            raise ConfigError(
                "the 'transformers' and 'torch' packages are required for HFBackend; "
                "install requirements.txt or use --backend dummy"
            ) from exc
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        if quantized and adapter_path is not None:
            raise ConfigError(
                "int8 quantization is supported on the base model only; "
                "run the adapter eval without --quantized"
            )

        self._torch = torch
        self._tokenizer = AutoTokenizer.from_pretrained(
            str(model_path or settings.model_id),
            local_files_only=settings.offline,
        )
        model_kwargs = {"local_files_only": settings.offline}
        if torch.cuda.is_available():
            model_kwargs["device_map"] = "auto"
        else:
            model_kwargs["dtype"] = torch.float32  # v5 renamed torch_dtype -> dtype
        self._model = AutoModelForCausalLM.from_pretrained(
            str(model_path or settings.model_id), **model_kwargs
        )
        if adapter_path is not None:
            from peft import PeftModel  # lazy

            self._model = PeftModel.from_pretrained(self._model, str(adapter_path))
        if quantized:
            from .quantize import quantize_int8

            self._model = quantize_int8(self._model)
        self._model.eval()
        if not torch.cuda.is_available():
            self._model.to("cpu")
        suffix = "+int8" if quantized else ""
        self.name = f"hf:{self._model.config.name_or_path}{suffix}"

    def answer(self, prompt: str, max_new_tokens: int) -> Generation:
        torch = self._torch
        inputs = self._tokenizer(prompt, return_tensors="pt")
        if not torch.cuda.is_available():
            inputs = {k: v.to("cpu") for k, v in inputs.items()}
        prompt_tokens = inputs["input_ids"].shape[1]
        started = time.perf_counter()
        with torch.no_grad():
            output = self._model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,  # greedy: deterministic evals
                pad_token_id=self._tokenizer.eos_token_id,
            )
        latency_ms = (time.perf_counter() - started) * 1000.0
        completion = output[0][prompt_tokens:]
        text = self._tokenizer.decode(completion, skip_special_tokens=True)
        return Generation(
            text=text,
            completion_tokens=int(completion.shape[0]),
            latency_ms=latency_ms,
        )


def _http_post_json(url: str, payload: dict, timeout: float) -> dict:
    """Single stubbable point for HTTP; raises ConfigError on any failure."""
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ConfigError(f"request to {url} failed: {exc}") from exc


class OllamaBackend:
    """Local ollama server (loopback only). Greedy decoding via temperature 0.

    Ollama is a local process, so this backend is allowed even in offline mode
    (no external network involved). Fails closed if the server is down.
    """

    name = "ollama"

    def __init__(self, settings: Settings, model_name: str | None = None,
                 url: str | None = None, request_timeout: float = 300.0) -> None:
        self._model = model_name or settings.ollama_model
        self._url = (url or settings.ollama_url).rstrip("/") + "/api/generate"
        self._timeout = request_timeout
        self.name = f"ollama:{self._model}"

    def answer(self, prompt: str, max_new_tokens: int) -> Generation:
        started = time.perf_counter()
        payload = {
            "model": self._model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.0, "num_predict": max_new_tokens},
        }
        try:
            data = _http_post_json(self._url, payload, self._timeout)
        except ConfigError as exc:
            raise ConfigError(
                f"{exc}; is the ollama server running? (`ollama serve`) "
                f"and is model {self._model!r} pulled? (`ollama list`)"
            ) from exc
        latency_ms = (time.perf_counter() - started) * 1000.0
        text = str(data.get("response", ""))
        tokens = int(data.get("eval_count") or 0)
        if data.get("error"):
            raise ConfigError(f"ollama error: {data['error']}")
        return Generation(text=text, completion_tokens=tokens, latency_ms=latency_ms)


def make_backend(settings: Settings, kind: str, model_path: str | None = None,
                 adapter_path: str | None = None, model_name: str | None = None,
                 quantized: bool = False) -> Backend:
    if kind == "dummy":
        return DummyBackend()
    if kind == "hf":
        return HFBackend(settings, model_path=model_path, adapter_path=adapter_path,
                         quantized=quantized)
    if kind == "ollama":
        return OllamaBackend(settings, model_name=model_name)
    raise ConfigError(f"unknown backend {kind!r} (expected 'dummy', 'hf' or 'ollama')")
