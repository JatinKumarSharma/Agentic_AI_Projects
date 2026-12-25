"""Dynamic int8 quantization for CPU serving (torch.ao.quantization).

Dynamic quantization needs no calibration data and works on CPU: Linear
layers become qint8. Save/load goes through a state_dict round-trip into a
freshly quantized model (the standard recipe for dynamically quantized
modules).
"""

from __future__ import annotations

from pathlib import Path

import torch


def quantize_int8(model):
    """Replace Linear layers with dynamically-quantized int8 versions (in place).

    Note: torch.ao.quantization is deprecated in torch 2.15+ in favor of
    torchao; it still works here, and swapping the backend later does not
    change the eval harness (the Backend protocol hides it).
    """
    return torch.ao.quantization.quantize_dynamic(model, {torch.nn.Linear}, dtype=torch.qint8)


def save_quantized(model, path: str | Path) -> Path:
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    out = path / "quantized-state-dict.pt"
    torch.save(model.state_dict(), out)
    return out


def load_quantized(model, state_dict_path: str | Path):
    """Load a saved quantized state_dict into an already-quantized model."""
    state = torch.load(state_dict_path, map_location="cpu", weights_only=True)
    model.load_state_dict(state)
    return model


def dir_size_bytes(path: str | Path) -> int:
    path = Path(path)
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())
