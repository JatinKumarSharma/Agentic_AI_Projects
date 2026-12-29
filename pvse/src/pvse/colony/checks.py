"""Deterministic checks and semantic output gates for the colony and its lines."""

from __future__ import annotations

import html
import math
import re
import struct
import zlib
from pathlib import Path
from typing import Any, Iterable

from pvse import languages
from pvse.line.models import Issue

MAX_WORDS_PER_SECOND = 2.8
MIN_SHRINK_FACTOR = 0.75
GENERIC_OPENERS = ("welcome to", "in this video", "today we will", "let's dive", "let us dive")

_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
_PLACEHOLDER_RES = [
    re.compile(r"\{[^}]*\}"),
    re.compile(r"\[[^\]]*\]"),
    re.compile(r"\bsce(?:ne|nario)\s+\d+\b", re.IGNORECASE),
    re.compile(r"\bpart\s+\d+\b", re.IGNORECASE),
    re.compile(r"\b(todo|tbd|placeholder|lorem ipsum|xxx)\b", re.IGNORECASE),
]


_UNICODE_WORD_RE = re.compile(r"[^\W_]+(?:['’.-][^\W_]+)*", re.UNICODE)


def words(text: str) -> list[str]:
    return languages.unicode_words(text)


def word_count(text: str) -> int:
    return len(words(text))


def normalise_text(text: str) -> str:
    return " ".join(part.lower() for part in languages.unicode_words(text))


def numbers_in(text: str) -> list[str]:
    return _NUMBER_RE.findall(text or "")


def number_issues(text: str, allowed_source: str, field: str) -> list[Issue]:
    allowed = set(numbers_in(allowed_source))
    issues: list[Issue] = []
    for number in numbers_in(text):
        if number not in allowed:
            issues.append(
                Issue(
                    code="invented_number",
                    field=field,
                    message=f"Number {number!r} does not appear in the brief.",
                    hint="Use only numbers written in the brief, or write the amount in words.",
                )
            )
    return issues


def placeholder_issues(text: str, field: str = "") -> list[Issue]:
    issues: list[Issue] = []
    for pattern in _PLACEHOLDER_RES:
        match = pattern.search(text or "")
        if match:
            issues.append(
                Issue(
                    code="placeholder",
                    field=field,
                    message=f"Template placeholder {match.group(0)!r} left in the text.",
                )
            )
            break
    return issues


def sentence_overlap(a: str, b: str) -> float:
    tokens_a = set(normalise_text(a).split())
    tokens_b = set(normalise_text(b).split())
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def reading_speed_issues(
    text: str, duration_seconds: float, field: str, *, language: str | None = None
) -> list[Issue]:
    if duration_seconds <= 0:
        return []
    limit = max(3.0, MAX_WORDS_PER_SECOND * duration_seconds) + 0.05
    count = languages.text_units(text, language)
    if count > limit:
        return [
            Issue(
                code="reading_speed",
                field=field,
                message=(
                    f"{count} words must be read in {duration_seconds:.1f}s "
                    f"(limit {limit:.1f} at {MAX_WORDS_PER_SECOND} words/s)."
                ),
                hint="Shorten the line or lengthen the scene.",
            )
        ]
    return []


# -- PNG reading and image gates -------------------------------------------


class PngError(ValueError):
    pass


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _unfilter_none(line: bytearray, previous: bytearray, channels: int) -> None:
    return


def _unfilter_sub(line: bytearray, previous: bytearray, channels: int) -> None:
    for i in range(channels, len(line)):
        line[i] = (line[i] + line[i - channels]) & 0xFF


def _unfilter_up(line: bytearray, previous: bytearray, channels: int) -> None:
    for i in range(len(line)):
        line[i] = (line[i] + previous[i]) & 0xFF


def _unfilter_average(line: bytearray, previous: bytearray, channels: int) -> None:
    for i in range(len(line)):
        left = line[i - channels] if i >= channels else 0
        line[i] = (line[i] + ((left + previous[i]) >> 1)) & 0xFF


def _unfilter_paeth(line: bytearray, previous: bytearray, channels: int) -> None:
    for i in range(len(line)):
        left = line[i - channels] if i >= channels else 0
        up = previous[i]
        up_left = previous[i - channels] if i >= channels else 0
        line[i] = (line[i] + _paeth(left, up, up_left)) & 0xFF


_PNG_UNFILTERS = (
    _unfilter_none,
    _unfilter_sub,
    _unfilter_up,
    _unfilter_average,
    _unfilter_paeth,
)


def read_png_rgb(path: str | Path) -> tuple[int, int, bytes]:
    """Decode an 8-bit PNG (grey, RGB, grey+alpha or RGBA, non-interlaced) to RGB bytes."""
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise PngError("not a PNG file")
    pos = 8
    width = height = bit_depth = color_type = 0
    interlace = 0
    idat = bytearray()
    while pos + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[pos : pos + 8])
        payload = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, bit_depth, color_type, _comp, _filter, interlace = struct.unpack(">IIBBBBB", payload)
        elif kind == b"IDAT":
            idat.extend(payload)
        elif kind == b"IEND":
            break
    if bit_depth != 8 or interlace != 0 or color_type not in (0, 2, 4, 6):
        raise PngError(f"unsupported PNG format (depth={bit_depth}, type={color_type}, interlace={interlace})")
    channels = {0: 1, 2: 3, 4: 2, 6: 4}[color_type]
    stride = width * channels
    raw = zlib.decompress(bytes(idat))
    if len(raw) < height * (stride + 1):
        raise PngError("truncated PNG data")
    previous = bytearray(stride)
    rows: list[bytes] = []
    offset = 0
    for _ in range(height):
        filter_type = raw[offset]
        offset += 1
        line = bytearray(raw[offset : offset + stride])
        offset += stride
        if filter_type >= len(_PNG_UNFILTERS):
            raise PngError(f"unknown PNG filter {filter_type}")
        _PNG_UNFILTERS[filter_type](line, previous, channels)
        rows.append(bytes(line))
        previous = line
    expand = _PNG_COLOR_TO_RGB[color_type]
    rgb = b"".join(expand(row, width) for row in rows)
    return width, height, rgb


def _row_rgb(row: bytes, width: int) -> bytes:
    return bytes(row[: width * 3])


def _row_grey(row: bytes, width: int) -> bytes:
    out = bytearray(width * 3)
    for x in range(width):
        value = row[x]
        out[x * 3 : x * 3 + 3] = bytes((value, value, value))
    return bytes(out)


def _row_grey_alpha(row: bytes, width: int) -> bytes:
    out = bytearray(width * 3)
    for x in range(width):
        value = row[x * 2]
        out[x * 3 : x * 3 + 3] = bytes((value, value, value))
    return bytes(out)


def _row_rgba(row: bytes, width: int) -> bytes:
    out = bytearray(width * 3)
    for x in range(width):
        out[x * 3 : x * 3 + 3] = row[x * 4 : x * 4 + 3]
    return bytes(out)


_PNG_COLOR_TO_RGB = {0: _row_grey, 2: _row_rgb, 4: _row_grey_alpha, 6: _row_rgba}


def _corner_bg(width: int, height: int, rgb: bytes) -> tuple[int, int, int]:
    samples = []
    for x, y in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
        index = (y * width + x) * 3
        samples.append((rgb[index], rgb[index + 1], rgb[index + 2]))
    return tuple(sorted(sample[c] for sample in samples)[len(samples) // 2] for c in range(3))  # type: ignore[return-value]


def image_stats(path: str | Path, *, step: int = 2, tolerance: int = 18) -> dict[str, Any]:
    width, height, rgb = read_png_rgb(path)
    bg = _corner_bg(width, height, rgb)
    total = 0
    lum_sum = 0.0
    lum_sq = 0.0
    nonbg = 0
    edges = {"left": 0, "right": 0, "top": 0, "bottom": 0}
    x_min, y_min, x_max, y_max = width, height, -1, -1
    upper_limit = int(height * 0.7)
    for y in range(0, height, step):
        row = y * width * 3
        for x in range(0, width, step):
            index = row + x * 3
            r, g, b = rgb[index], rgb[index + 1], rgb[index + 2]
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            total += 1
            lum_sum += lum
            lum_sq += lum * lum
            if abs(r - bg[0]) > tolerance or abs(g - bg[1]) > tolerance or abs(b - bg[2]) > tolerance:
                nonbg += 1
                if x < x_min:
                    x_min = x
                if x > x_max:
                    x_max = x
                if y < y_min:
                    y_min = y
                if y > y_max:
                    y_max = y
                if y < upper_limit:
                    if x <= step:
                        edges["left"] += 1
                    if x >= width - 1 - step:
                        edges["right"] += 1
                    if y <= step:
                        edges["top"] += 1
                if y >= height - 1 - step:
                    edges["bottom"] += 1
    mean = lum_sum / max(1, total)
    variance = max(0.0, lum_sq / max(1, total) - mean * mean)
    return {
        "width": width,
        "height": height,
        "mean": mean,
        "std": math.sqrt(variance),
        "nonbg_ratio": nonbg / max(1, total),
        "bg": bg,
        "edges": edges,
        "bbox": (x_min, y_min, x_max, y_max) if x_max >= 0 else None,
    }


def image_diff(path_a: str | Path, path_b: str | Path, *, step: int = 4) -> float:
    wa, ha, rgb_a = read_png_rgb(path_a)
    wb, hb, rgb_b = read_png_rgb(path_b)
    if (wa, ha) != (wb, hb):
        return 1.0
    total = 0
    diff = 0.0
    for y in range(0, ha, step):
        row = y * wa * 3
        for x in range(0, wa, step):
            index = row + x * 3
            diff += (
                abs(rgb_a[index] - rgb_b[index])
                + abs(rgb_a[index + 1] - rgb_b[index + 1])
                + abs(rgb_a[index + 2] - rgb_b[index + 2])
            ) / 3.0
            total += 1
    return diff / max(1, total)


def still_sequence_issues(
    paths: Iterable[str | Path],
    *,
    label: str = "stills",
    min_std: float = 3.0,
    min_nonbg: float = 0.005,
    min_diff: float = 0.003,
    require_change: bool = True,
) -> list[Issue]:
    """Blank, near-empty and unchanged-stage gates over a sequence of PNG stills."""
    issues: list[Issue] = []
    path_list = [Path(p) for p in paths]
    previous: Path | None = None
    for index, path in enumerate(path_list):
        if not path.exists():
            issues.append(Issue(code="still_missing", field=f"{label}[{index}]", message=f"Still {path.name} is missing."))
            previous = None
            continue
        try:
            stats = image_stats(path)
        except (OSError, PngError) as exc:
            issues.append(
                Issue(code="still_unreadable", severity="warn", field=f"{label}[{index}]", message=f"Could not read still {path.name}: {exc}")
            )
            previous = None
            continue
        if stats["std"] < min_std:
            issues.append(
                Issue(
                    code="blank_still",
                    field=f"{label}[{index}]",
                    message=f"Still {path.name} looks blank (brightness spread {stats['std']:.1f}).",
                )
            )
        elif stats["nonbg_ratio"] < min_nonbg:
            issues.append(
                Issue(
                    code="empty_still",
                    field=f"{label}[{index}]",
                    message=f"Still {path.name} shows almost nothing over the background.",
                )
            )
        if previous is not None and require_change:
            delta = image_diff(previous, path)
            if delta < min_diff:
                issues.append(
                    Issue(
                        code="unchanged_still",
                        field=f"{label}[{index}]",
                        message=f"Still {path.name} is nearly identical to the previous still (diff {delta:.4f}).",
                    )
                )
        previous = path
    return issues


def row_foreground_stats(path: str | Path, *, step: int = 2, tolerance: int = 18) -> dict[str, Any]:
    """Foreground stats against a per-row background median (handles gradients and a ground plane)."""
    width, height, rgb = read_png_rgb(path)
    columns = list(range(0, width, max(step * 4, 8)))
    rows = list(range(0, height, step))
    rows_x = list(range(0, width, step))
    total = 0
    lum_sum = 0.0
    lum_sq = 0.0
    fg = 0
    edges = {"left": 0, "right": 0, "top": 0}
    x_min, y_min, x_max, y_max = width, height, -1, -1
    for y in rows:
        base = y * width * 3
        med = []
        for channel in range(3):
            values = sorted(rgb[base + x * 3 + channel] for x in columns)
            med.append(values[len(values) // 2])
        for x in rows_x:
            index = base + x * 3
            r, g, b = rgb[index], rgb[index + 1], rgb[index + 2]
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            total += 1
            lum_sum += lum
            lum_sq += lum * lum
            if abs(r - med[0]) > tolerance or abs(g - med[1]) > tolerance or abs(b - med[2]) > tolerance:
                fg += 1
                if x < x_min:
                    x_min = x
                if x > x_max:
                    x_max = x
                if y < y_min:
                    y_min = y
                if y > y_max:
                    y_max = y
                if y <= step:
                    edges["top"] += 1
                if y < int(height * 0.8):
                    if x <= step:
                        edges["left"] += 1
                    if x >= width - 1 - step:
                        edges["right"] += 1
    mean = lum_sum / max(1, total)
    variance = max(0.0, lum_sq / max(1, total) - mean * mean)
    return {
        "width": width,
        "height": height,
        "std": math.sqrt(variance),
        "fg_ratio": fg / max(1, total),
        "edges": edges,
        "bbox": (x_min, y_min, x_max, y_max) if x_max >= 0 else None,
    }


def character_still_issues(
    paths: Iterable[str | Path],
    *,
    label: str = "character stills",
    min_std: float = 3.0,
    min_std_fg: float = 1.5,
) -> list[Issue]:
    """Character render gates: not blank, body visible and not clipped at the side or top edges."""
    issues: list[Issue] = []
    path_list = [Path(p) for p in paths]
    for index, path in enumerate(path_list):
        if not path.exists():
            issues.append(Issue(code="still_missing", field=f"{label}[{index}]", message=f"Still {path.name} is missing."))
            continue
        try:
            stats = row_foreground_stats(path)
        except (OSError, PngError) as exc:
            issues.append(
                Issue(code="still_unreadable", severity="warn", field=f"{label}[{index}]", message=f"Could not read still {path.name}: {exc}")
            )
            continue
        if stats["std"] < min_std and stats["fg_ratio"] < 0.01:
            issues.append(
                Issue(code="blank_still", field=f"{label}[{index}]", message=f"Character still {path.name} looks blank.")
            )
            continue
        if stats["fg_ratio"] < 0.01:
            issues.append(
                Issue(code="empty_still", field=f"{label}[{index}]", message=f"No character body found in {path.name}.")
            )
            continue
        for edge in ("left", "right", "top"):
            if stats["edges"][edge] >= 3:
                issues.append(
                    Issue(
                        code="clipped_character",
                        field=f"{label}[{index}]",
                        message=f"Character touches the {edge} edge in {path.name}; the body is clipped by the frame.",
                    )
                )
    return issues


# -- vector text gates ------------------------------------------------------

_TEXT_RE = re.compile(r'<text\b[^>]*font-size="([0-9.]+)"[^>]*>(.*?)</text>', re.DOTALL)
_TAG_RE = re.compile(r"<[^>]+>")


def svg_text_info(path: str | Path) -> tuple[list[str], list[float]]:
    try:
        source = Path(path).read_text(encoding="utf-8")
    except OSError:
        return [], []
    texts: list[str] = []
    sizes: list[float] = []
    for size, body in _TEXT_RE.findall(source):
        sizes.append(float(size))
        texts.append(html.unescape(_TAG_RE.sub("", body)).strip())
    return texts, sizes


def vector_text_gates(
    scenes: list[dict[str, Any]],
    layer_paths: list[dict[str, str]],
    aspect: str,
    *,
    aspect_sizes: dict[str, tuple[int, int]],
    guidance: dict[str, Any] | None = None,
) -> list[Issue]:
    """Semantic gates read from the compiled SVG layers of the vector line."""
    issues: list[Issue] = []
    width, height = aspect_sizes.get(aspect, aspect_sizes["16:9"])
    title_base = round(width * 0.082)
    subtitle_base = max(24, round(width * 0.022))
    seen_on_screen: dict[str, int] = {}
    for index, scene in enumerate(scenes):
        field = f"scenes[{index}]"
        layers = layer_paths[index] if index < len(layer_paths) else {}
        on_screen = str(scene.get("on_screen_text") or "").strip()
        narration = str(scene.get("narration") or "").strip()
        duration = float(scene.get("duration_seconds") or 0)
        language = str(scene.get("language") or "en")
        for name, expected, base_size in (
            ("title", on_screen, title_base),
            ("subtitle", narration, subtitle_base),
        ):
            path = layers.get(name)
            if not path:
                issues.append(Issue(code="missing_layer", field=f"{field}.{name}", message=f"Missing {name} layer."))
                continue
            texts, sizes = svg_text_info(path)
            joined = " ".join(texts).strip()
            if not texts:
                issues.append(
                    Issue(code="text_missing", field=f"{field}.{name}", message=f"No text found in {name} layer.")
                )
                continue
            if "…" in joined or "..." in joined:
                issues.append(
                    Issue(
                        code="text_truncated",
                        field=f"{field}.{name}",
                        message=f"{name.capitalize()} was cut off with an ellipsis instead of shrinking to fit.",
                    )
                )
            if normalise_text(expected) not in normalise_text(joined):
                issues.append(
                    Issue(
                        code="text_missing",
                        field=f"{field}.{name}",
                        message=f"The accepted {name} text is not the text rendered in the SVG layer.",
                    )
                )
            factor = (min(sizes) / base_size) if sizes and base_size else 1.0
            if factor <= MIN_SHRINK_FACTOR:
                issues.append(
                    Issue(
                        code="text_shrink",
                        field=f"{field}.{name}",
                        message=(
                            f"{name.capitalize()} text shrank to {factor:.2f} of base size "
                            f"(must stay above {MIN_SHRINK_FACTOR})."
                        ),
                        hint="Shorten the line so it fits without micro-type.",
                    )
                )
        issues.extend(reading_speed_issues(narration, duration, f"{field}.narration", language=language))
        issues.extend(placeholder_issues(on_screen, f"{field}.on_screen_text"))
        issues.extend(placeholder_issues(narration, f"{field}.narration"))
        key = normalise_text(on_screen)
        if key:
            if key in seen_on_screen:
                issues.append(
                    Issue(
                        code="duplicate_text",
                        field=f"{field}.on_screen_text",
                        message=f"On-screen text repeats scene {seen_on_screen[key] + 1}.",
                    )
                )
            else:
                seen_on_screen[key] = index
        if index == 0 and guidance:
            low = narration.lower()
            if (
                not narration
                or languages.text_units(narration, language) < 3
                or any(low.startswith(op) for op in GENERIC_OPENERS)
            ):
                issues.append(
                    Issue(
                        code="hook_missing",
                        field="scenes[0].narration",
                        message="Scene 0 does not open with the hook the accepted platform advice asked for.",
                        hint=guidance.get("hook") or "",
                    )
                )
    return issues
