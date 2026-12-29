"""Minimal PNG encoder using only the standard library."""

import struct
import zlib
from typing import Union

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _chunk(kind: bytes, payload: bytes) -> bytes:
    return (
        struct.pack(">I", len(payload))
        + kind
        + payload
        + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
    )


def encode_png(width: int, height: int, rgb_bytes: Union[bytes, bytearray]) -> bytes:
    """Encode 8-bit RGB pixel data (top-left origin, row-major) as a PNG."""
    if width <= 0 or height <= 0:
        raise ValueError("PNG width and height must be positive")
    expected = width * height * 3
    if len(rgb_bytes) != expected:
        raise ValueError(f"Expected {expected} RGB bytes, got {len(rgb_bytes)}")
    stride = width * 3
    raw = bytearray()
    view = memoryview(rgb_bytes)
    for y in range(height):
        raw.append(0)
        raw.extend(view[y * stride:(y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        PNG_SIGNATURE
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + _chunk(b"IEND", b"")
    )


def write_png(path: str, width: int, height: int, rgb_bytes: Union[bytes, bytearray]) -> None:
    data = encode_png(width, height, rgb_bytes)
    with open(path, "wb") as handle:
        handle.write(data)
