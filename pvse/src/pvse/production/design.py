"""Vector scene design: turns script scenes into SVG layers for the renderer."""

from __future__ import annotations

import html
import math
from pathlib import Path
from typing import Any

from pvse import languages
from pvse.production import vector_looks, vector_styles
from pvse.production.models import SceneSpec

ASPECTS: dict[str, tuple[int, int]] = {
    "16:9": (1920, 1080),
    "9:16": (1080, 1920),
    "1:1": (1080, 1080),
}

PALETTES: dict[str, dict[str, str]] = {
    "cinematic": {
        "bg_top": "#070b14", "bg_bottom": "#13213a", "ink": "#f5f1e6",
        "accent": "#e8b04b", "muted": "#93a7c4", "plate": "#080c15",
    },
    "documentary": {
        "bg_top": "#0e1512", "bg_bottom": "#1d2f26", "ink": "#f3f0e4",
        "accent": "#d8b24a", "muted": "#a2b8a8", "plate": "#0a100d",
    },
    "minimal": {
        "bg_top": "#f5f2ea", "bg_bottom": "#e4ddcd", "ink": "#15171c",
        "accent": "#d9482b", "muted": "#6c7078", "plate": "#15171c",
    },
    "ad": {
        "bg_top": "#0b0b14", "bg_bottom": "#241c40", "ink": "#ffffff",
        "accent": "#ff5a3c", "muted": "#bdb8dc", "plate": "#0e0c1a",
    },
}

DISPLAY_FONTS = {
    "cinematic": "Georgia, 'Times New Roman', serif",
    "documentary": "Georgia, 'Times New Roman', serif",
    "minimal": "'Segoe UI', 'Helvetica Neue', Arial, sans-serif",
    "ad": "'Segoe UI', 'Helvetica Neue', Arial, sans-serif",
}
BODY_FONT = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
SUBTITLE_INK = "#f6f4ee"


def palette_for(style: str) -> dict[str, str]:
    if style in PALETTES:
        return PALETTES[style]
    return vector_styles.preset_palette(style) or PALETTES["cinematic"]


def display_font_for(style: str) -> str:
    if style in DISPLAY_FONTS:
        return DISPLAY_FONTS[style]
    return vector_styles.preset_font(style) or DISPLAY_FONTS["cinematic"]


def style_label(style: str) -> str:
    return vector_styles.style_label(style)


def _esc(text: str) -> str:
    return html.escape(text, quote=True)


def _wrap(text: str, max_chars: int, language: str = "en") -> list[str]:
    clean = " ".join(text.split())
    if not clean:
        return [""]
    if languages.is_cjk(language):
        limit = max(2, max_chars)
        return [clean[i : i + limit] for i in range(0, len(clean), limit)]
    words = clean.split(" ")
    lines: list[str] = []
    current = ""
    for word in words:
        pieces = [word[i : i + max_chars] for i in range(0, len(word), max_chars)] if len(word) > max_chars else [word]
        for piece in pieces:
            if not current:
                current = piece
            elif len(current) + 1 + len(piece) <= max_chars:
                current += " " + piece
            else:
                lines.append(current)
                current = piece
    if current:
        lines.append(current)
    return lines or [""]


def _fit_text(
    text: str,
    max_width: float,
    max_lines: int,
    base_size: int,
    char_ratio: float,
    min_size: int,
    language: str = "en",
) -> tuple[int, list[str]]:
    size = base_size
    ratio = 0.94 if languages.is_cjk(language) else char_ratio
    while True:
        max_chars = max(2 if languages.is_cjk(language) else 6, int(max_width / (size * ratio)))
        lines = _wrap(text, max_chars, language)
        if len(lines) <= max_lines or size <= min_size:
            if len(lines) > max_lines:
                lines = lines[:max_lines]
                lines[-1] = lines[-1].rstrip(" ,.;:") + "…"
            return size, lines
        size = max(min_size, int(size * 0.9))


def _font_for(base: str, language: str) -> str:
    if languages.resolve_language(language).script == "Latin":
        return base
    return f"{base}, {languages.font_stack_for(language)}"


def _motif_rings(w: int, h: int, p: dict[str, str]) -> str:
    u = min(w, h)
    cx, cy = w * 0.80, h * 0.28
    parts = []
    ring_palette = (p["accent"], p["muted"])
    for i, r in enumerate([0.09, 0.145, 0.20, 0.255, 0.31]):
        color = ring_palette[i % len(ring_palette)]
        parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{u * r:.1f}" fill="none" '
            f'stroke="{color}" stroke-opacity="{0.62 - i * 0.10:.2f}" stroke-width="{u * 0.0035:.1f}"/>'
        )
    parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{u * 0.022:.1f}" fill="{p["accent"]}"/>')
    return "".join(parts)


def _motif_bars(w: int, h: int, p: dict[str, str]) -> str:
    u = min(w, h)
    bar_w = w * 0.026
    gap = w * 0.013
    base_x = w * 0.60
    bottom = h * 0.80
    parts = []
    bar_palette = ((p["accent"], 0.85), (p["muted"], 0.28), (p["muted"], 0.28))
    for i in range(8):
        height = u * (0.14 + 0.20 * (0.5 + 0.5 * math.sin(i * 0.9 + 0.4)))
        x = base_x + i * (bar_w + gap)
        color, opacity = bar_palette[i % len(bar_palette)]
        parts.append(
            f'<rect x="{x:.1f}" y="{bottom - height:.1f}" width="{bar_w:.1f}" height="{height:.1f}" '
            f'rx="{bar_w / 2:.1f}" fill="{color}" fill-opacity="{opacity:.2f}"/>'
        )
    return "".join(parts)


def _motif_grid(w: int, h: int, p: dict[str, str]) -> str:
    u = min(w, h)
    step = u * 0.042
    radius = u * 0.0036
    parts = []
    grid_palette = (p["accent"], p["muted"], p["muted"], p["muted"])
    for row in range(7):
        for col in range(10):
            x = w * 0.58 + col * step
            y = h * 0.14 + row * step
            if x > w * 0.95 or y > h * 0.70:
                continue
            color = grid_palette[(row + col) % len(grid_palette)]
            parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius:.1f}" fill="{color}" fill-opacity="0.42"/>'
            )
    cx, cy, size = w * 0.80, h * 0.33, u * 0.20
    parts.append(
        f'<rect x="{cx - size / 2:.1f}" y="{cy - size / 2:.1f}" width="{size:.1f}" height="{size:.1f}" '
        f'transform="rotate(14 {cx:.1f} {cy:.1f})" fill="none" stroke="{p["accent"]}" '
        f'stroke-opacity="0.55" stroke-width="{u * 0.004:.1f}"/>'
    )
    return "".join(parts)


def _motif_waves(w: int, h: int, p: dict[str, str]) -> str:
    u = min(w, h)
    parts = []
    for k in range(3):
        y = h * (0.62 + k * 0.07)
        amp = u * (0.045 + k * 0.012)
        color = p["accent"] if k == 0 else p["muted"]
        opacity = 0.55 - k * 0.16
        parts.append(
            f'<path d="M 0 {y:.1f} C {w * 0.22:.1f} {y - amp:.1f}, {w * 0.36:.1f} {y + amp:.1f}, '
            f'{w * 0.55:.1f} {y:.1f} S {w * 0.86:.1f} {y - amp:.1f}, {w} {y + amp * 0.4:.1f}" '
            f'fill="none" stroke="{color}" stroke-opacity="{opacity:.2f}" stroke-width="{u * 0.004:.1f}"/>'
        )
    return "".join(parts)


def _motif_orbit(w: int, h: int, p: dict[str, str]) -> str:
    u = min(w, h)
    cx, cy = w * 0.78, h * 0.30
    rx, ry = u * 0.26, u * 0.085
    parts = []
    for k in range(3):
        color = p["accent"] if k == 0 else p["muted"]
        parts.append(
            f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" '
            f'transform="rotate({k * 60} {cx:.1f} {cy:.1f})" fill="none" stroke="{color}" '
            f'stroke-opacity="{0.55 - k * 0.12:.2f}" stroke-width="{u * 0.0038:.1f}"/>'
        )
    dot_x = cx + rx * math.cos(-0.6)
    dot_y = cy + ry * math.sin(-0.6)
    parts.append(f'<circle cx="{dot_x:.1f}" cy="{dot_y:.1f}" r="{u * 0.016:.1f}" fill="{p["accent"]}"/>')
    parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{u * 0.030:.1f}" fill="{p["accent"]}" fill-opacity="0.85"/>')
    return "".join(parts)


_MOTIFS = {
    "rings": _motif_rings,
    "bars": _motif_bars,
    "grid": _motif_grid,
    "waves": _motif_waves,
    "orbit": _motif_orbit,
}


def _svg(w: int, h: int, body: str, *, responsive: bool = False) -> str:
    size = 'width="100%" height="100%"' if responsive else f'width="{w}" height="{h}"'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" {size} '
        f'viewBox="0 0 {w} {h}">{body}</svg>'
    )


def _background_body(scene: SceneSpec, w: int, h: int, style: str, p: dict[str, str], total: int) -> str:
    u = min(w, h)
    motif = _MOTIFS.get(scene.motif, _motif_rings)
    number = f"{scene.index + 1:02d}"
    kicker = f"{style_label(style)}  ·  {number} / {total:02d}"
    display = display_font_for(style)
    look = vector_looks.background_look(style, scene, w, h, p, total)
    art = look if look is not None else (
        f'<rect width="{w}" height="{h}" fill="url(#glow)"/>' + motif(w, h, p)
    )
    return (
        '<defs>'
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{p["bg_top"]}"/><stop offset="1" stop-color="{p["bg_bottom"]}"/>'
        '</linearGradient>'
        '<radialGradient id="glow" cx="0.5" cy="0.42" r="0.75">'
        f'<stop offset="0" stop-color="{p["accent"]}" stop-opacity="0.10"/>'
        f'<stop offset="1" stop-color="{p["accent"]}" stop-opacity="0"/>'
        '</radialGradient>'
        '</defs>'
        f'<rect width="{w}" height="{h}" fill="url(#bg)"/>'
        + art
        + f'<text x="{w * 0.055:.1f}" y="{h * 0.94:.1f}" font-family="{display}" '
        f'font-size="{u * 0.30:.1f}" font-weight="700" fill="{p["ink"]}" opacity="0.06">{number}</text>'
        + f'<rect x="{w * 0.055:.1f}" y="{h * 0.075:.1f}" width="{u * 0.012:.1f}" height="{u * 0.012:.1f}" fill="{p["accent"]}"/>'
        + f'<text x="{w * 0.055 + u * 0.026:.1f}" y="{h * 0.075 + u * 0.011:.1f}" font-family="{BODY_FONT}" '
        f'font-size="{u * 0.0165:.1f}" letter-spacing="{u * 0.003:.1f}" fill="{p["muted"]}">{_esc(kicker)}</text>'
    )


def _title_body(scene: SceneSpec, w: int, h: int, style: str, p: dict[str, str]) -> str:
    u = min(w, h)
    language = scene.language or "en"
    rtl = languages.is_rtl(language)
    display = _font_for(display_font_for(style), language)
    text = (scene.on_screen_text or scene.title).strip()
    base = round(w * 0.082)
    size, lines = _fit_text(
        text, w * 0.80, 3, base, char_ratio=0.56, min_size=round(w * 0.035), language=language
    )
    line_h = size * 1.08
    block_h = line_h * len(lines)
    top = h * 0.44 - block_h / 2
    x = w * 0.925 if rtl else w * 0.075
    anchor = ' text-anchor="end"' if rtl else ""
    direction = ' direction="rtl"' if rtl else ""
    decor = vector_looks.title_decor(style, p, u)
    text_elems: list[str] = []
    back_elems: list[str] = []
    for i, line in enumerate(lines):
        y = top + size * 0.82 + i * line_h
        text_elems.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="{display}" font-size="{size}" font-weight="700"{anchor}{direction} '
            f'fill="{p["ink"]}" letter-spacing="{-size * 0.012:.1f}" {decor["text_attrs"]}>{_esc(line)}</text>'
        )
        if decor["back_attrs"]:
            back_elems.append(
                f'<text x="{x:.1f}" y="{y:.1f}" font-family="{display}" font-size="{size}" font-weight="700"{anchor}{direction} '
                f'letter-spacing="{-size * 0.012:.1f}" {decor["back_attrs"]}>{_esc(line)}</text>'
            )
    parts = [decor["defs"]]
    group_attrs = decor["group_attrs"]
    if group_attrs.startswith('transform="rotate'):
        parts.append(f'<g transform="{group_attrs[len("transform="):].strip(chr(34))}" transform-origin="{x:.1f} {h * 0.44:.1f}">')
    elif group_attrs:
        parts.append(f"<g {group_attrs}>")
    parts.extend(back_elems)
    parts.extend(text_elems)
    if group_attrs:
        parts.append("</g>")
    bar_y = top + block_h + size * 0.14
    bar_x = x - u * 0.09 if rtl else x
    parts.append(
        f'<rect x="{bar_x:.1f}" y="{bar_y:.1f}" width="{u * 0.09:.1f}" height="{max(4, round(u * 0.006))}" '
        f'rx="{u * 0.003:.1f}" fill="{p["accent"]}"/>'
    )
    return "".join(parts)


def _subtitle_parts(scene: SceneSpec, w: int, h: int, p: dict[str, str]) -> tuple[str, int]:
    language = scene.language or "en"
    rtl = languages.is_rtl(language)
    cjk = languages.is_cjk(language)
    narration = (scene.narration or scene.title).strip()
    base = max(24, round(w * 0.022))
    char_ratio = 0.95 if cjk else 0.54
    size, lines = _fit_text(
        narration,
        w * 0.70,
        3,
        base,
        char_ratio=char_ratio,
        min_size=max(20, round(w * 0.015)),
        language=language,
    )
    line_h = size * 1.36
    pad_y = size * 0.62
    left_pad = size * 0.5
    right_pad = size * 0.85
    bar_w = max(4, round(size * 0.09))
    gap = size * 0.55
    text_w = max(languages.text_units(line, language) for line in lines) * size * char_ratio
    plate_w = min(w * 0.94, left_pad + bar_w + gap + text_w + right_pad)
    band_w = w
    band_h = int(round(line_h * len(lines) + pad_y * 2 + 8))
    plate_x = (band_w - plate_w) / 2
    bar_x = plate_x + plate_w - left_pad - bar_w if rtl else plate_x + left_pad
    parts = [
        f'<rect x="{plate_x:.1f}" y="4" width="{plate_w:.1f}" height="{band_h - 8}" '
        f'rx="{size * 0.42:.1f}" fill="{p["plate"]}" fill-opacity="0.88"/>',
        f'<rect x="{bar_x:.1f}" y="{pad_y + 4:.1f}" width="{bar_w}" '
        f'height="{band_h - 8 - pad_y * 2:.1f}" rx="{bar_w / 2:.1f}" fill="{p["accent"]}"/>',
    ]
    text_x = plate_x + plate_w - right_pad if rtl else plate_x + left_pad + bar_w + gap
    anchor = ' text-anchor="end"' if rtl else ""
    direction = ' direction="rtl"' if rtl else ""
    font = _font_for(BODY_FONT, language)
    for i, line in enumerate(lines):
        y = 4 + pad_y + size * 0.82 + i * line_h
        parts.append(
            f'<text x="{text_x:.1f}" y="{y:.1f}" font-family="{font}" font-size="{size}"{anchor}{direction} '
            f'fill="{SUBTITLE_INK}">{_esc(line)}</text>'
        )
    return "".join(parts), band_h


def design_scene_assets(
    scene: SceneSpec,
    aspect: str,
    style: str,
    total_scenes: int,
    workspace: Path,
    width: int | None = None,
    height: int | None = None,
) -> dict[str, Any]:
    """Write background/title/subtitle/preview SVGs for one scene and return layer layout."""
    if width and height:
        w, h = int(width), int(height)
    else:
        w, h = ASPECTS.get(aspect, ASPECTS["16:9"])
    palette = palette_for(style)
    display_font = _font_for(display_font_for(style), scene.language or "en")

    assets_dir = workspace / "assets"
    previews_dir = workspace / "previews"
    assets_dir.mkdir(parents=True, exist_ok=True)
    previews_dir.mkdir(parents=True, exist_ok=True)
    stem = f"scene_{scene.index + 1:02d}"

    bg_body = _background_body(scene, w, h, style, palette, total_scenes)
    title_body = _title_body(scene, w, h, style, palette)
    subtitle_body, band_h = _subtitle_parts(scene, w, h, palette)

    margin = round(h * 0.045)
    subtitle_top = h - margin - band_h
    subtitle_y = (subtitle_top + band_h / 2) / h

    bg_path = assets_dir / f"{stem}_background.svg"
    title_path = assets_dir / f"{stem}_title.svg"
    subtitle_path = assets_dir / f"{stem}_subtitle.svg"
    preview_path = previews_dir / f"{stem}.svg"

    bg_path.write_text(_svg(w, h, bg_body), encoding="utf-8")
    title_path.write_text(_svg(w, h, title_body), encoding="utf-8")
    subtitle_path.write_text(_svg(w, band_h, subtitle_body), encoding="utf-8")
    preview_path.write_text(
        _svg(
            w,
            h,
            bg_body
            + title_body
            + f'<g transform="translate(0 {subtitle_top})">{subtitle_body}</g>',
            responsive=True,
        ),
        encoding="utf-8",
    )

    depths = vector_looks.layer_depths(style)
    return {
        "canvas": {"width": w, "height": h},
        "style": style,
        "display_font": display_font,
        "effects": {**vector_styles.effects_for(style), "accent": palette["accent"]},
        "look": vector_looks.look_name(style),
        "layers": {
            "background": {"path": str(bg_path), "width": w, "height": h, "position": (0.5, 0.5), "depth": depths["background"]},
            "title": {"path": str(title_path), "width": w, "height": h, "position": (0.5, 0.5), "depth": depths["title"]},
            "subtitle": {
                "path": str(subtitle_path),
                "width": w,
                "height": band_h,
                "position": (0.5, round(subtitle_y, 4)),
                "depth": depths["subtitle"],
            },
        },
    }
