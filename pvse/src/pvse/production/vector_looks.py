"""Style-specific SVG looks for vector scenes.

Each look draws the full background art for one visual style (nebula glow,
frosted glass, liquid gradients, risograph grain, painterly flat action,
isometric blocks, clay, watercolour, paper, sketch, neon, retro, glitch,
silhouette, cel shading). The Remotion scene layer adds the animated parts
(bloom, light sweep, grain, halftone, boil, parallax, smear frames).
"""

from __future__ import annotations

import math
from typing import Callable

from pvse.production import vector_styles
from pvse.production.models import SceneSpec


def _rng(seed: int) -> Callable[[], float]:
    state = (seed * 2654435761 + 0x9E3779B9) & 0xFFFFFFFF

    def nxt() -> float:
        nonlocal state
        state = (1664525 * state + 1013904223) & 0xFFFFFFFF
        return state / 4294967296.0

    return nxt


def look_name(style: str) -> str:
    return str(vector_styles.effects_for(style).get("look", "clean"))


def _accent(p: dict[str, str], key: str, fallback: str) -> str:
    return p.get(key, fallback)


# ---------------------------------------------------------------- cosmic


def _cosmic(w: int, h: int, p: dict[str, str], rnd: Callable[[], float]) -> str:
    u = min(w, h)
    a2 = _accent(p, "accent2", "#ff4fd8")
    a3 = _accent(p, "accent3", "#4f8cff")
    a4 = _accent(p, "accent4", "#39e6c8")
    parts = [
        "<defs>",
        f'<filter id="cxBlur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="{u * 0.055:.1f}"/></filter>',
        f'<filter id="cxSoft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="{u * 0.010:.1f}"/></filter>',
        f'<radialGradient id="cxFlare" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#fff8ec" stop-opacity="0.95"/>'
        f'<stop offset="0.35" stop-color="{p["accent"]}" stop-opacity="0.55"/><stop offset="1" stop-color="{p["accent"]}" stop-opacity="0"/></radialGradient>',
        f'<linearGradient id="cxBeam" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{a2}"/>'
        f'<stop offset="0.45" stop-color="{p["accent"]}"/><stop offset="1" stop-color="{a4}"/></linearGradient>',
        "</defs>",
    ]
    clouds = ((a3, 0.30), (a2, 0.42), (a3, 0.34), (a2, 0.30), (p["accent"], 0.26), (a4, 0.24), (a3, 0.28))
    for i, (color, op) in enumerate(clouds):
        cx = w * (0.34 + 0.50 * rnd())
        cy = h * (0.18 + 0.66 * rnd())
        rx = u * (0.10 + 0.15 * rnd())
        ry = rx * (0.55 + 0.45 * rnd())
        parts.append(
            f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{color}" '
            f'fill-opacity="{op:.2f}" filter="url(#cxBlur)"/>'
        )
    for _ in range(78):
        sx, sy = w * rnd(), h * rnd()
        r = u * (0.0012 + 0.0024 * rnd())
        color = (p["ink"], a3, a4, p["ink"], a2)[int(rnd() * 5)]
        parts.append(
            f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{r:.2f}" fill="{color}" fill-opacity="{0.35 + 0.6 * rnd():.2f}"/>'
        )
    x0, y0 = w * 0.10, h * 0.40
    x1, y1 = w * 0.90, h * 0.62
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    parts.append(
        f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="url(#cxBeam)" '
        f'stroke-opacity="0.55" stroke-width="{u * 0.045:.1f}" filter="url(#cxSoft)"/>'
    )
    parts.append(
        f'<path d="M {x0:.1f} {y0:.1f} Q {mx:.1f} {my - u * 0.09:.1f} {x1:.1f} {y1:.1f} '
        f'Q {mx:.1f} {my + u * 0.07:.1f} {x0:.1f} {y0:.1f} Z" fill="url(#cxBeam)" fill-opacity="0.85" filter="url(#cxSoft)"/>'
    )
    parts.append(
        f'<path d="M {x0:.1f} {y0:.1f} C {mx - w * 0.08:.1f} {my - u * 0.10:.1f}, {mx + w * 0.10:.1f} {my - u * 0.12:.1f}, {x1:.1f} {y1:.1f}" '
        f'fill="none" stroke="{p["ink"]}" stroke-opacity="0.9" stroke-width="{u * 0.006:.1f}" stroke-linecap="round"/>'
    )
    parts.append(
        f'<path d="M {x0:.1f} {y0:.1f} C {mx - w * 0.06:.1f} {my + u * 0.06:.1f}, {mx + w * 0.06:.1f} {my - u * 0.05:.1f}, {x1:.1f} {y1:.1f}" '
        f'fill="none" stroke="{p["accent"]}" stroke-opacity="0.75" stroke-width="{u * 0.004:.1f}"/>'
    )
    parts.append(f'<circle cx="{x0 + w * 0.05:.1f}" cy="{y0 - h * 0.03:.1f}" r="{u * 0.16:.1f}" fill="url(#cxFlare)"/>')
    fx, fy = x0 + w * 0.05, y0 - h * 0.03
    for ang in (0, 90):
        parts.append(
            f'<rect x="{fx - u * 0.11:.1f}" y="{fy - u * 0.004:.1f}" width="{u * 0.22:.1f}" height="{u * 0.008:.1f}" '
            f'rx="{u * 0.004:.1f}" fill="{p["ink"]}" fill-opacity="0.85" transform="rotate({ang} {fx:.1f} {fy:.1f})"/>'
        )
    for _ in range(9):
        spx, spy = w * (0.2 + 0.7 * rnd()), h * (0.12 + 0.75 * rnd())
        sr = u * (0.008 + 0.012 * rnd())
        parts.append(
            f'<path d="M {spx:.1f} {spy - sr:.1f} L {spx + sr * 0.25:.1f} {spy:.1f} L {spx:.1f} {spy + sr:.1f} '
            f'L {spx - sr * 0.25:.1f} {spy:.1f} Z" fill="{p["ink"]}" fill-opacity="0.75"/>'
        )
    return "".join(parts)


# ---------------------------------------------------------------- glass


def _glass(w: int, h: int, p: dict[str, str], rnd: Callable[[], float]) -> str:
    u = min(w, h)
    a2 = _accent(p, "accent2", "#4de1ff")
    a3 = _accent(p, "accent3", "#ff9a3d")
    parts = [
        "<defs>",
        f'<filter id="glBlur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="{u * 0.06:.1f}"/></filter>',
        f'<filter id="glSoft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="{u * 0.016:.1f}"/></filter>',
        f'<linearGradient id="glStroke" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0.75"/>'
        f'<stop offset="0.5" stop-color="{p["accent"]}" stop-opacity="0.35"/><stop offset="1" stop-color="{a2}" stop-opacity="0.65"/></linearGradient>',
        f'<linearGradient id="glPanel" x1="0" y1="0" x2="0.6" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0.20"/>'
        f'<stop offset="0.55" stop-color="{p["accent"]}" stop-opacity="0.08"/><stop offset="1" stop-color="{a2}" stop-opacity="0.14"/></linearGradient>',
        f'<linearGradient id="glStreak" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{a3}" stop-opacity="0"/>'
        f'<stop offset="0.45" stop-color="{a3}" stop-opacity="0.65"/><stop offset="0.75" stop-color="{p["accent"]}" stop-opacity="0.55"/>'
        f'<stop offset="1" stop-color="{a2}" stop-opacity="0"/></linearGradient>',
        f'<clipPath id="glClipCircle"><circle cx="{w * 0.29:.1f}" cy="{h * 0.52:.1f}" r="{u * 0.24:.1f}"/></clipPath>',
        f'<clipPath id="glClipRect"><rect x="{w * 0.56:.1f}" y="{h * 0.17:.1f}" width="{w * 0.36:.1f}" height="{h * 0.64:.1f}" rx="{u * 0.035:.1f}"/></clipPath>',
        "</defs>",
    ]
    for i in range(7):
        cx, cy = w * rnd(), h * rnd()
        rx = u * (0.14 + 0.22 * rnd())
        color = (p["accent"], a2, p["accent"], a3)[i % 4]
        parts.append(
            f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{rx * 0.55:.1f}" fill="{color}" '
            f'fill-opacity="{0.14 + 0.12 * rnd():.2f}" filter="url(#glBlur)"/>'
        )
    for k in range(4):
        y = h * (0.24 + k * 0.17)
        x0 = w * (0.04 + 0.06 * rnd())
        x1 = w * (0.62 + 0.30 * rnd())
        parts.append(
            f'<path d="M {x0:.1f} {y:.1f} C {w * 0.35:.1f} {y - h * 0.10:.1f}, {w * 0.55:.1f} {y + h * 0.09:.1f}, {x1:.1f} {y - h * 0.04:.1f}" '
            f'fill="none" stroke="url(#glStreak)" stroke-width="{u * (0.020 + 0.014 * (k % 2)):.1f}" stroke-linecap="round" filter="url(#glSoft)"/>'
        )
    step = max(6.0, w / 150.0)
    x = step
    while x < w:
        parts.append(
            f'<line x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{h}" stroke="#ffffff" stroke-opacity="{0.025 + 0.02 * rnd():.3f}" stroke-width="1"/>'
        )
        x += step * (2 + int(rnd() * 3))
    c_cx, c_cy, c_r = w * 0.29, h * 0.52, u * 0.24
    r_x, r_y, r_w, r_h, r_rx = w * 0.56, h * 0.17, w * 0.36, h * 0.64, u * 0.035
    parts.append(f'<circle cx="{c_cx:.1f}" cy="{c_cy:.1f}" r="{c_r:.1f}" fill="url(#glPanel)" stroke="url(#glStroke)" stroke-width="{u * 0.003:.1f}"/>')
    parts.append(
        f'<path d="M {c_cx - c_r * 0.72:.1f} {c_cy - c_r * 0.70:.1f} A {c_r:.1f} {c_r:.1f} 0 0 1 {c_cx + c_r * 0.45:.1f} {c_cy - c_r * 0.88:.1f}" '
        f'fill="none" stroke="#ffffff" stroke-opacity="0.55" stroke-width="{u * 0.004:.1f}" stroke-linecap="round"/>'
    )
    parts.append(
        f'<rect x="{r_x:.1f}" y="{r_y:.1f}" width="{r_w:.1f}" height="{r_h:.1f}" rx="{r_rx:.1f}" '
        f'fill="url(#glPanel)" stroke="url(#glStroke)" stroke-width="{u * 0.003:.1f}"/>'
    )
    parts.append(
        f'<line x1="{r_x + r_rx:.1f}" y1="{r_y + u * 0.012:.1f}" x2="{r_x + r_w - r_rx:.1f}" y2="{r_y + u * 0.012:.1f}" '
        f'stroke="#ffffff" stroke-opacity="0.45" stroke-width="{u * 0.0025:.1f}"/>'
    )
    for _ in range(12):
        sx, sy = w * rnd(), h * rnd()
        sr = u * (0.006 + 0.016 * rnd())
        parts.append(
            f'<path d="M {sx:.1f} {sy - sr:.1f} L {sx + sr * 0.22:.1f} {sy:.1f} L {sx:.1f} {sy + sr:.1f} '
            f'L {sx - sr * 0.22:.1f} {sy:.1f} Z" fill="#ffffff" fill-opacity="{0.5 + 0.4 * rnd():.2f}"/>'
        )
        parts.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{sr * 0.9:.1f}" fill="{p["ink"]}" fill-opacity="0.18" filter="url(#glSoft)"/>')
    return "".join(parts)


# ---------------------------------------------------------------- liquid


def _blob_path(cx: float, cy: float, rx: float, ry: float, rnd: Callable[[], float]) -> str:
    n = 10
    pts = []
    for i in range(n):
        ang = 2 * math.pi * i / n
        k = 0.78 + 0.42 * rnd()
        pts.append((cx + math.cos(ang) * rx * k, cy + math.sin(ang) * ry * k))
    d = f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(n):
        p0, p1, p2, p3 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C {c1[0]:.1f} {c1[1]:.1f}, {c2[0]:.1f} {c2[1]:.1f}, {p2[0]:.1f} {p2[1]:.1f}"
    return d + " Z"


def _liquid(w: int, h: int, p: dict[str, str], rnd: Callable[[], float]) -> str:
    u = min(w, h)
    a2 = _accent(p, "accent2", "#4b6bff")
    a3 = _accent(p, "accent3", "#ff9ad2")
    parts = [
        "<defs>",
        f'<linearGradient id="lqA" x1="0.15" y1="0" x2="0.85" y2="1"><stop offset="0" stop-color="{a3}"/>'
        f'<stop offset="0.45" stop-color="{p["accent"]}"/><stop offset="1" stop-color="{a2}"/></linearGradient>',
        f'<linearGradient id="lqB" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{p["accent"]}"/>'
        f'<stop offset="0.55" stop-color="#7a2bd8"/><stop offset="1" stop-color="{a2}"/></linearGradient>',
        '<radialGradient id="lqHi" cx="0.35" cy="0.30" r="0.55"><stop offset="0" stop-color="#ffffff" stop-opacity="0.78"/>'
        '<stop offset="0.55" stop-color="#ffffff" stop-opacity="0.10"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient>',
        f'<radialGradient id="lqRim" cx="0.5" cy="0.5" r="0.5"><stop offset="0.7" stop-color="{a3}" stop-opacity="0"/>'
        f'<stop offset="1" stop-color="{a3}" stop-opacity="0.45"/></radialGradient>',
        "</defs>",
    ]
    for _ in range(5):
        x = w * rnd()
        y = h * rnd()
        parts.append(
            f'<path d="M {x:.1f} {y:.1f} C {x + w * 0.22:.1f} {y - h * 0.14:.1f}, {x + w * 0.42:.1f} {y + h * 0.16:.1f}, {x + w * 0.70:.1f} {y:.1f}" '
            f'fill="none" stroke="{a2}" stroke-opacity="0.30" stroke-width="{u * 0.002:.1f}"/>'
        )
    blobs = [
        (0.18, 0.20, 0.30, 0.22, "lqA"),
        (0.78, 0.22, 0.26, 0.20, "lqB"),
        (0.86, 0.72, 0.30, 0.24, "lqA"),
        (0.30, 0.80, 0.34, 0.22, "lqB"),
        (0.54, 0.46, 0.18, 0.13, "lqA"),
    ]
    for fx, fy, frx, fry, fill in blobs:
        cx, cy, rx, ry = w * fx, h * fy, u * frx, u * fry
        parts.append(f'<path d="{_blob_path(cx, cy, rx, ry, rnd)}" fill="url(#{fill})"/>')
        parts.append(
            f'<ellipse cx="{cx - rx * 0.30:.1f}" cy="{cy - ry * 0.38:.1f}" rx="{rx * 0.55:.1f}" ry="{ry * 0.42:.1f}" '
            f'fill="url(#lqHi)" transform="rotate(-18 {cx:.1f} {cy:.1f})"/>'
        )
        parts.append(
            f'<path d="{_blob_path(cx, cy, rx * 1.02, ry * 1.02, _rng(int(cx + cy)))}" fill="none" '
            f'stroke="{a3}" stroke-opacity="0.28" stroke-width="{u * 0.0025:.1f}"/>'
        )
    for _ in range(9):
        cx, cy = w * rnd(), h * rnd()
        r = u * (0.008 + 0.022 * rnd())
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="url(#lqB)"/>')
        parts.append(f'<circle cx="{cx - r * 0.3:.1f}" cy="{cy - r * 0.35:.1f}" r="{r * 0.32:.1f}" fill="#ffffff" fill-opacity="0.55"/>')
    return "".join(parts)


# ---------------------------------------------------------------- risograph


def _risograph(w: int, h: int, p: dict[str, str], rnd: Callable[[], float]) -> str:
    u = min(w, h)
    a2 = _accent(p, "accent2", "#3f9bb8")
    a3 = _accent(p, "accent3", "#e0a92e")
    a4 = _accent(p, "accent4", "#e8795a")
    parts = [
        "<defs>",
        '<filter id="rgGrain" x="0" y="0" width="100%" height="100%">'
        '<feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="7" stitchTiles="stitch"/>'
        '<feColorMatrix type="matrix" values="0 0 0 0 0.16  0 0 0 0 0.12  0 0 0 0 0.22  0 0 0 0.95 -0.32"/>'
        "</filter>",
        '<filter id="rgLight" x="0" y="0" width="100%" height="100%">'
        '<feTurbulence type="fractalNoise" baseFrequency="1.1" numOctaves="2" seed="19" stitchTiles="stitch"/>'
        '<feColorMatrix type="matrix" values="0 0 0 0 1  0 0 0 0 0.98  0 0 0 0 0.94  0 0 0 0.9 -0.42"/>'
        "</filter>",
        "</defs>",
    ]
    shapes: list[tuple[str, str]] = []
    cx, cy, r = w * 0.78, h * 0.30, u * 0.17
    shapes.append(("circle", f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{a3}"/>'))
    shapes.append(("circle", f'<circle cx="{cx + u * 0.014:.1f}" cy="{cy + u * 0.010:.1f}" r="{r:.1f}" fill="{a4}" fill-opacity="0.35"/>'))
    ax, ay, aw, ah = w * 0.64, h * 0.52, w * 0.20, h * 0.40
    shapes.append(("arch", f'<path d="M {ax:.1f} {ay + ah:.1f} V {ay + aw * 0.5:.1f} A {aw / 2:.1f} {aw / 2:.1f} 0 0 1 {ax + aw:.1f} {ay + aw * 0.5:.1f} V {ay + ah:.1f} Z" fill="{p["accent"]}"/>'))
    shapes.append(("arch", f'<path d="M {ax + u * 0.012:.1f} {ay + ah:.1f} V {ay + aw * 0.5:.1f} A {aw / 2:.1f} {aw / 2:.1f} 0 0 1 {ax + aw + u * 0.012:.1f} {ay + aw * 0.5:.1f} V {ay + ah:.1f} Z" fill="{a2}" fill-opacity="0.30"/>'))
    wy = h * 0.72
    shapes.append(("wave", f'<path d="M 0 {wy:.1f} C {w * 0.18:.1f} {wy - u * 0.08:.1f}, {w * 0.32:.1f} {wy + u * 0.08:.1f}, {w * 0.5:.1f} {wy:.1f} S {w * 0.86:.1f} {wy - u * 0.06:.1f}, {w} {wy + u * 0.04:.1f} V {h} H 0 Z" fill="{a2}" fill-opacity="0.55"/>'))
    for k in range(3):
        rr = u * (0.06 + k * 0.035)
        shapes.append(("rings", f'<circle cx="{w * 0.20:.1f}" cy="{h * 0.30:.1f}" r="{rr:.1f}" fill="none" stroke="{p["accent"]}" stroke-opacity="0.75" stroke-width="{u * 0.012:.1f}"/>'))
    for _, svg in shapes:
        parts.append(svg)
    parts.append(f'<rect width="{w}" height="{h}" filter="url(#rgLight)" style="mix-blend-mode:screen" opacity="0.5"/>')
    parts.append(f'<rect width="{w}" height="{h}" filter="url(#rgGrain)" style="mix-blend-mode:multiply" opacity="0.62"/>')
    return "".join(parts)


# ---------------------------------------------------------------- bold action


def _action(w: int, h: int, p: dict[str, str], rnd: Callable[[], float]) -> str:
    u = min(w, h)
    a2 = _accent(p, "accent2", "#f2c66b")
    a3 = _accent(p, "accent3", "#2a1109")
    parts = [
        "<defs>",
        f'<filter id="acBrush" x="-10%" y="-10%" width="120%" height="120%">'
        f'<feTurbulence type="fractalNoise" baseFrequency="0.010 0.070" numOctaves="3" seed="11" result="n"/>'
        f'<feDisplacementMap in="SourceGraphic" in2="n" scale="{u * 0.045:.1f}" xChannelSelector="R" yChannelSelector="G"/>'
        f'<feGaussianBlur stdDeviation="{u * 0.002:.1f}"/></filter>',
        f'<filter id="acGrain" x="0" y="0" width="100%" height="100%">'
        '<feTurbulence type="fractalNoise" baseFrequency="0.7" numOctaves="2" seed="5" stitchTiles="stitch"/>'
        '<feColorMatrix type="matrix" values="0 0 0 0 0.10  0 0 0 0 0.03  0 0 0 0 0.01  0 0 0 0.9 -0.35"/>'
        "</filter>",
        "</defs>",
    ]
    for k in range(7):
        y = h * (0.08 + k * 0.14)
        amp = h * (0.05 + 0.04 * rnd())
        color = (a3, p["bg_top"], "#a83a18", a3, "#b5441c")[k % 5]
        parts.append(
            f'<path d="M {-w * 0.05:.1f} {y:.1f} C {w * 0.25:.1f} {y - amp:.1f}, {w * 0.6:.1f} {y + amp:.1f}, {w * 1.05:.1f} {y - amp * 0.4:.1f}" '
            f'fill="none" stroke="{color}" stroke-opacity="{0.35 + 0.25 * rnd():.2f}" stroke-width="{h * (0.07 + 0.09 * rnd()):.1f}" filter="url(#acBrush)"/>'
        )
    parts.append(
        f'<path d="M {w * 0.58:.1f} {h * 0.10:.1f} C {w * 0.72:.1f} {h * 0.20:.1f}, {w * 0.82:.1f} {h * 0.42:.1f}, {w * 0.96:.1f} {h * 0.52:.1f} '
        f'L {w * 0.94:.1f} {h * 0.62:.1f} C {w * 0.78:.1f} {h * 0.52:.1f}, {w * 0.64:.1f} {h * 0.30:.1f}, {w * 0.50:.1f} {h * 0.16:.1f} Z" fill="{a2}"/>'
    )
    parts.append(f'<circle cx="{w * 0.80:.1f}" cy="{h * 0.28:.1f}" r="{u * 0.105:.1f}" fill="{p["accent"]}"/>')
    parts.append(f'<circle cx="{w * 0.80:.1f}" cy="{h * 0.28:.1f}" r="{u * 0.068:.1f}" fill="{p["bg_top"]}"/>')
    parts.append(
        f'<path d="M 0 {h * 0.86:.1f} C {w * 0.22:.1f} {h * 0.74:.1f}, {w * 0.42:.1f} {h * 0.88:.1f}, {w * 0.62:.1f} {h * 0.82:.1f} '
        f'L {w * 0.70:.1f} {h:.1f} H 0 Z" fill="{a3}" fill-opacity="0.92"/>'
    )
    parts.append(
        f'<path d="M {w * 0.06:.1f} {h * 0.60:.1f} C {w * 0.24:.1f} {h * 0.52:.1f}, {w * 0.44:.1f} {h * 0.64:.1f}, {w * 0.66:.1f} {h * 0.58:.1f}" '
        f'fill="none" stroke="{p["ink"]}" stroke-opacity="0.85" stroke-width="{u * 0.010:.1f}" stroke-linecap="round"/>'
    )
    for _ in range(46):
        sx, sy = w * (0.45 + 0.5 * rnd()), h * (0.1 + 0.85 * rnd())
        parts.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{u * (0.0015 + 0.004 * rnd()):.2f}" fill="{a3}" fill-opacity="{0.3 + 0.5 * rnd():.2f}"/>')
    parts.append(f'<rect width="{w}" height="{h}" filter="url(#acGrain)" style="mix-blend-mode:multiply" opacity="0.5"/>')
    return "".join(parts)


# ---------------------------------------------------------------- isometric


def _iso_box(cx: float, cy: float, size: float, height: float, top: str, left: str, right: str) -> str:
    dx = size * 0.866
    dy = size * 0.5
    top_pts = f"{cx:.1f},{cy - dy:.1f} {cx + dx:.1f},{cy:.1f} {cx:.1f},{cy + dy:.1f} {cx - dx:.1f},{cy:.1f}"
    left_pts = f"{cx - dx:.1f},{cy:.1f} {cx:.1f},{cy + dy:.1f} {cx:.1f},{cy + dy + height:.1f} {cx - dx:.1f},{cy + height:.1f}"
    right_pts = f"{cx:.1f},{cy + dy:.1f} {cx + dx:.1f},{cy:.1f} {cx + dx:.1f},{cy + height:.1f} {cx:.1f},{cy + dy + height:.1f}"
    return (
        f'<polygon points="{top_pts}" fill="{top}"/>'
        f'<polygon points="{left_pts}" fill="{left}"/>'
        f'<polygon points="{right_pts}" fill="{right}"/>'
    )


def _shade(hex_color: str, factor: float) -> str:
    raw = hex_color.lstrip("#")
    if len(raw) != 6:
        return hex_color
    r, g, b = (int(raw[i : i + 2], 16) for i in (0, 2, 4))
    if factor >= 1:
        mix = min(1.0, factor - 1)
        r, g, b = (int(c + (255 - c) * mix) for c in (r, g, b))
    else:
        r, g, b = (int(c * factor) for c in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


def _isometric(w: int, h: int, p: dict[str, str], rnd: Callable[[], float]) -> str:
    u = min(w, h)
    parts = []
    horizon = h * 0.36
    for k in range(1, 9):
        y = horizon + (h - horizon) * (k / 8) ** 1.6
        parts.append(f'<line x1="0" y1="{y:.1f}" x2="{w}" y2="{y:.1f}" stroke="{p["muted"]}" stroke-opacity="0.10" stroke-width="1"/>')
    for k in range(-8, 16):
        x0 = w * 0.5 + k * u * 0.16
        parts.append(f'<line x1="{w * 0.5:.1f}" y1="{horizon:.1f}" x2="{x0:.1f}" y2="{h}" stroke="{p["muted"]}" stroke-opacity="0.10" stroke-width="1"/>')
    base_colors = (p["accent"], _accent(p, "accent2", "#f5c542"), p["muted"], _shade(p["accent"], 0.8), _accent(p, "accent3", "#5fb7d4"))
    boxes = []
    for i in range(11):
        bx = w * (0.50 + 0.46 * rnd())
        by = h * (0.46 + 0.34 * rnd())
        size = u * (0.035 + 0.045 * rnd())
        height = u * (0.06 + 0.24 * rnd())
        color = base_colors[int(rnd() * len(base_colors))]
        boxes.append((by + height, bx, by, size, height, color))
    for _, bx, by, size, height, color in sorted(boxes):
        parts.append(
            f'<ellipse cx="{bx:.1f}" cy="{by + size * 0.5 + height:.1f}" rx="{size * 1.05:.1f}" ry="{size * 0.42:.1f}" '
            f'fill="#000000" fill-opacity="0.22"/>'
        )
        parts.append(_iso_box(bx, by, size, height, _shade(color, 1.35), _shade(color, 0.78), _shade(color, 0.55)))
    return "".join(parts)


# ---------------------------------------------------------------- clay / watercolor / paper


def _soft_blobs(w: int, h: int, p: dict[str, str], rnd: Callable[[], float], *, clay: bool) -> str:
    u = min(w, h)
    a2 = _accent(p, "accent2", p["muted"])
    parts = [
        "<defs>",
        f'<filter id="clClay" x="-10%" y="-10%" width="120%" height="120%">'
        f'<feTurbulence type="fractalNoise" baseFrequency="0.012" numOctaves="2" seed="3" result="n"/>'
        f'<feDisplacementMap in="SourceGraphic" in2="n" scale="{u * (0.018 if clay else 0.05):.1f}" xChannelSelector="R" yChannelSelector="G"/>'
        f'<feGaussianBlur stdDeviation="{u * (0.0012 if clay else 0.006):.1f}"/></filter>',
        f'<radialGradient id="clHi" cx="0.35" cy="0.30" r="0.65"><stop offset="0" stop-color="#ffffff" stop-opacity="{0.45 if clay else 0.22}"/>'
        '<stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient>',
        "</defs>",
    ]
    for i in range(5 if clay else 6):
        cx, cy = w * rnd(), h * rnd()
        rx = u * (0.14 + 0.16 * rnd())
        ry = rx * (0.55 + 0.35 * rnd())
        color = (p["accent"], a2, p["muted"], p["accent"], a2)[i % 5]
        parts.append(
            f'<g filter="url(#clClay)"><ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" '
            f'fill="{color}" fill-opacity="{0.55 if clay else 0.42}"/>'
            f'<ellipse cx="{cx - rx * 0.2:.1f}" cy="{cy - ry * 0.3:.1f}" rx="{rx * 0.75:.1f}" ry="{ry * 0.6:.1f}" fill="url(#clHi)"/></g>'
        )
        if clay:
            for k in range(3):
                rr = rx * (0.3 + k * 0.18)
                parts.append(
                    f'<path d="M {cx - rr:.1f} {cy:.1f} A {rr:.1f} {rr * 0.7:.1f} 0 0 1 {cx + rr:.1f} {cy:.1f}" fill="none" '
                    f'stroke="#ffffff" stroke-opacity="0.18" stroke-width="{u * 0.003:.1f}"/>'
                )
    return "".join(parts)


def _clay(w: int, h: int, p: dict[str, str], rnd: Callable[[], float]) -> str:
    return _soft_blobs(w, h, p, rnd, clay=True)


def _watercolor(w: int, h: int, p: dict[str, str], rnd: Callable[[], float]) -> str:
    return _soft_blobs(w, h, p, rnd, clay=False)


def _paper(w: int, h: int, p: dict[str, str], rnd: Callable[[], float]) -> str:
    u = min(w, h)
    parts = [
        "<defs>",
        f'<filter id="paShadow" x="-10%" y="-10%" width="120%" height="120%"><feDropShadow dx="{u * 0.004:.1f}" dy="{u * 0.008:.1f}" stdDeviation="{u * 0.006:.1f}" flood-color="#000000" flood-opacity="0.28"/></filter>',
        '<filter id="paGrain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="0.8" numOctaves="2" seed="9" stitchTiles="stitch"/>'
        '<feColorMatrix type="matrix" values="0 0 0 0 0.2  0 0 0 0 0.16  0 0 0 0 0.12  0 0 0 0.85 -0.35"/></filter>',
        "</defs>",
    ]
    colors = (p["accent"], _accent(p, "accent2", p["muted"]), p["muted"], _accent(p, "accent3", p["accent"]))
    for k in range(4):
        y = h * (0.55 + k * 0.12)
        color = colors[k % len(colors)]
        parts.append(
            f'<path d="M {-w * 0.02:.1f} {y:.1f} C {w * 0.22:.1f} {y - u * 0.16:.1f}, {w * 0.40:.1f} {y + u * 0.08:.1f}, {w * 0.62:.1f} {y - u * 0.06:.1f} '
            f'S {w * 0.90:.1f} {y - u * 0.14:.1f}, {w * 1.02:.1f} {y:.1f} V {h + u * 0.05:.1f} H {-w * 0.02:.1f} Z" fill="{color}" fill-opacity="{0.55 + 0.1 * k:.2f}" filter="url(#paShadow)"/>'
        )
    for _ in range(3):
        cx, cy = w * (0.55 + 0.38 * rnd()), h * (0.12 + 0.3 * rnd())
        r = u * (0.04 + 0.06 * rnd())
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{p["accent"]}" fill-opacity="0.7" filter="url(#paShadow)"/>')
    parts.append(f'<rect width="{w}" height="{h}" filter="url(#paGrain)" style="mix-blend-mode:multiply" opacity="0.4"/>')
    return "".join(parts)


def _sketch(w: int, h: int, p: dict[str, str], rnd: Callable[[], float]) -> str:
    u = min(w, h)
    parts = [
        "<defs>",
        f'<filter id="skWobble" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" baseFrequency="0.04" numOctaves="2" seed="4" result="n"/>'
        f'<feDisplacementMap in="SourceGraphic" in2="n" scale="{u * 0.012:.1f}"/></filter>',
        '<filter id="skGrain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="13" stitchTiles="stitch"/>'
        '<feColorMatrix type="matrix" values="0 0 0 0 0.18  0 0 0 0 0.16  0 0 0 0 0.14  0 0 0 0.8 -0.35"/></filter>',
        "</defs>",
    ]
    for k in range(26):
        x = w * (0.52 + 0.44 * rnd())
        y = h * (0.10 + 0.76 * rnd())
        ln = u * (0.05 + 0.14 * rnd())
        ang = (-0.5 + 1.0 * rnd()) + (math.pi / 4 if k % 2 else 0)
        x2, y2 = x + math.cos(ang) * ln, y + math.sin(ang) * ln
        parts.append(
            f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{p["ink"]}" stroke-opacity="{0.18 + 0.3 * rnd():.2f}" '
            f'stroke-width="{u * (0.002 + 0.003 * rnd()):.1f}" stroke-linecap="round" filter="url(#skWobble)"/>'
        )
    parts.append(f'<rect width="{w}" height="{h}" filter="url(#skGrain)" style="mix-blend-mode:multiply" opacity="0.32"/>')
    return "".join(parts)


# ---------------------------------------------------------------- neon / retro / glitch


def _neon(w: int, h: int, p: dict[str, str], rnd: Callable[[], float]) -> str:
    u = min(w, h)
    a2 = _accent(p, "accent2", "#4de1ff")
    parts = [
        "<defs>",
        f'<filter id="neGlow" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="{u * 0.012:.1f}" result="b"/>'
        '<feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>',
        "</defs>",
    ]
    horizon = h * 0.66
    for k in range(1, 9):
        y = horizon + (h - horizon) * (k / 8) ** 1.7
        parts.append(f'<line x1="0" y1="{y:.1f}" x2="{w}" y2="{y:.1f}" stroke="{p["accent"]}" stroke-opacity="0.45" stroke-width="{u * 0.0025:.1f}" filter="url(#neGlow)"/>')
    for k in range(-6, 13):
        x0 = w * 0.5 + k * u * 0.14
        parts.append(f'<line x1="{w * 0.5:.1f}" y1="{horizon:.1f}" x2="{x0:.1f}" y2="{h}" stroke="{p["accent"]}" stroke-opacity="0.40" stroke-width="{u * 0.0025:.1f}" filter="url(#neGlow)"/>')
    parts.append(f'<circle cx="{w * 0.78:.1f}" cy="{h * 0.30:.1f}" r="{u * 0.16:.1f}" fill="none" stroke="{p["accent"]}" stroke-width="{u * 0.012:.1f}" filter="url(#neGlow)"/>')
    parts.append(f'<circle cx="{w * 0.78:.1f}" cy="{h * 0.30:.1f}" r="{u * 0.10:.1f}" fill="none" stroke="{a2}" stroke-width="{u * 0.008:.1f}" filter="url(#neGlow)"/>')
    parts.append(
        f'<rect x="{w * 0.56:.1f}" y="{h * 0.54:.1f}" width="{w * 0.34:.1f}" height="{h * 0.26:.1f}" rx="{u * 0.02:.1f}" '
        f'fill="none" stroke="{a2}" stroke-width="{u * 0.008:.1f}" filter="url(#neGlow)"/>'
    )
    for _ in range(20):
        parts.append(f'<circle cx="{w * rnd():.1f}" cy="{h * rnd():.1f}" r="{u * (0.002 + 0.004 * rnd()):.2f}" fill="{p["ink"]}" fill-opacity="0.6"/>')
    return "".join(parts)


def _retro(w: int, h: int, p: dict[str, str], rnd: Callable[[], float]) -> str:
    u = min(w, h)
    px = max(8.0, u * 0.024)
    parts = []
    for row in range(int(h // px) + 1):
        for col in range(int(w // px) + 1):
            if rnd() < 0.86:
                continue
            color = (p["accent"], p["muted"], _accent(p, "accent2", p["accent"]))[int(rnd() * 3)]
            parts.append(
                f'<rect x="{col * px:.1f}" y="{row * px:.1f}" width="{px * 0.92:.1f}" height="{px * 0.92:.1f}" '
                f'fill="{color}" fill-opacity="{0.25 + 0.4 * rnd():.2f}"/>'
            )
    parts.append(f'<rect width="{w}" height="{h}" fill="url(#rtScan)"/>')
    return (
        '<defs><pattern id="rtScan" width="4" height="4" patternUnits="userSpaceOnUse">'
        '<rect width="4" height="2" fill="#000000" fill-opacity="0.16"/></pattern></defs>' + "".join(parts)
    )


def _glitch(w: int, h: int, p: dict[str, str], rnd: Callable[[], float]) -> str:
    u = min(w, h)
    a2 = _accent(p, "accent2", "#4de1ff")
    parts = [
        "<defs>",
        '<pattern id="gxScan" width="6" height="6" patternUnits="userSpaceOnUse">'
        '<rect width="6" height="3" fill="#000000" fill-opacity="0.18"/></pattern>',
        "</defs>",
    ]
    for _ in range(16):
        y = h * rnd()
        bh = u * (0.004 + 0.02 * rnd())
        x = w * rnd()
        bw = w * (0.05 + 0.30 * rnd())
        color = (p["accent"], a2, "#ff4fa3", p["ink"])[int(rnd() * 4)]
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="{color}" fill-opacity="{0.25 + 0.35 * rnd():.2f}"/>')
        parts.append(f'<rect x="{x + u * 0.012:.1f}" y="{y + u * 0.006:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="{a2}" fill-opacity="0.22"/>')
    for k in range(5):
        parts.append(f'<line x1="0" y1="{h * rnd():.1f}" x2="{w}" y2="{h * rnd():.1f}" stroke="{p["ink"]}" stroke-opacity="0.18" stroke-width="{u * 0.002:.1f}"/>')
    parts.append(f'<rect width="{w}" height="{h}" fill="url(#gxScan)"/>')
    return "".join(parts)


def _silhouette(w: int, h: int, p: dict[str, str], rnd: Callable[[], float]) -> str:
    u = min(w, h)
    parts = [
        f'<circle cx="{w * 0.78:.1f}" cy="{h * 0.32:.1f}" r="{u * 0.17:.1f}" fill="{p["accent"]}" fill-opacity="0.85"/>',
        f'<path d="M 0 {h * 0.80:.1f} C {w * 0.2:.1f} {h * 0.68:.1f}, {w * 0.34:.1f} {h * 0.82:.1f}, {w * 0.52:.1f} {h * 0.74:.1f} '
        f'S {w * 0.82:.1f} {h * 0.86:.1f}, {w} {h * 0.72:.1f} V {h} H 0 Z" fill="{p["plate"]}" fill-opacity="0.92"/>',
        f'<path d="M {w * 0.58:.1f} {h * 0.80:.1f} L {w * 0.68:.1f} {h * 0.42:.1f} L {w * 0.72:.1f} {h * 0.42:.1f} L {w * 0.84:.1f} {h * 0.80:.1f} Z" fill="{p["plate"]}"/>',
        f'<path d="M {w * 0.70:.1f} {h * 0.42:.1f} L {w * 0.60:.1f} {h * 0.58:.1f}" stroke="{p["plate"]}" stroke-width="{u * 0.012:.1f}" stroke-linecap="round"/>',
    ]
    for _ in range(5):
        bx, by = w * (0.1 + 0.8 * rnd()), h * (0.1 + 0.35 * rnd())
        parts.append(
            f'<path d="M {bx:.1f} {by:.1f} q {u * 0.02:.1f} {-u * 0.012:.1f} {u * 0.04:.1f} 0 q {u * 0.02:.1f} {-u * 0.012:.1f} {u * 0.04:.1f} 0" '
            f'fill="none" stroke="{p["muted"]}" stroke-opacity="0.5" stroke-width="{u * 0.0025:.1f}"/>'
        )
    return "".join(parts)


def _cel(w: int, h: int, p: dict[str, str], rnd: Callable[[], float]) -> str:
    u = min(w, h)
    a2 = _accent(p, "accent2", p["muted"])
    parts = [
        f'<circle cx="{w * 0.80:.1f}" cy="{h * 0.26:.1f}" r="{u * 0.15:.1f}" fill="{p["accent"]}"/>',
        f'<path d="M {w * 0.80:.1f} {h * 0.26 - u * 0.15:.1f} A {u * 0.15:.1f} {u * 0.15:.1f} 0 0 1 {w * 0.80 + u * 0.15:.1f} {h * 0.26:.1f} '
        f'L {w * 0.80:.1f} {h * 0.26:.1f} Z" fill="{_shade(p["accent"], 0.62)}"/>',
        f'<path d="M 0 {h * 0.74:.1f} L {w * 0.24:.1f} {h * 0.50:.1f} L {w * 0.48:.1f} {h * 0.72:.1f} L {w * 0.72:.1f} {h * 0.44:.1f} L {w} {h * 0.70:.1f} V {h} H 0 Z" fill="{a2}"/>',
        f'<path d="M {w * 0.24:.1f} {h * 0.50:.1f} L {w * 0.48:.1f} {h * 0.72:.1f} L {w * 0.40:.1f} {h * 0.82:.1f} L {w * 0.16:.1f} {h * 0.60:.1f} Z" fill="{_shade(a2, 0.6)}"/>',
        f'<path d="M {w * 0.72:.1f} {h * 0.44:.1f} L {w} {h * 0.70:.1f} L {w} {h * 0.82:.1f} L {w * 0.64:.1f} {h * 0.56:.1f} Z" fill="{_shade(a2, 0.6)}"/>',
    ]
    for _ in range(6):
        parts.append(
            f'<path d="M {w * (0.08 + 0.84 * rnd()):.1f} {h * (0.10 + 0.28 * rnd()):.1f} q {u * 0.03:.1f} {-u * 0.016:.1f} {u * 0.06:.1f} 0" '
            f'fill="none" stroke="{p["ink"]}" stroke-opacity="0.4" stroke-width="{u * 0.003:.1f}" stroke-linecap="round"/>'
        )
    return "".join(parts)


_LOOKS: dict[str, Callable[[int, int, dict[str, str], Callable[[], float]], str]] = {
    "cosmic": _cosmic,
    "glass": _glass,
    "liquid": _liquid,
    "risograph": _risograph,
    "action": _action,
    "isometric": _isometric,
    "clay": _clay,
    "watercolor": _watercolor,
    "paper": _paper,
    "sketch": _sketch,
    "neon": _neon,
    "retro": _retro,
    "glitch": _glitch,
    "silhouette": _silhouette,
    "cel": _cel,
}


def background_look(style: str, scene: SceneSpec, w: int, h: int, palette: dict[str, str], total: int) -> str | None:
    """Full background art for styles with a dedicated look, else None for the default motif."""
    name = look_name(style)
    painter = _LOOKS.get(name)
    if painter is None:
        return None
    rnd = _rng(scene.index * 977 + 131 + len(name) * 31)
    return f'<g data-look="{name}">{painter(w, h, palette, rnd)}</g>'


def title_decor(style: str, p: dict[str, str], u: int) -> dict[str, str]:
    """SVG defs and attributes that style the title text for a look."""
    name = look_name(style)
    if name in {"cosmic", "neon", "glass", "liquid"}:
        color = p["accent"] if name != "glass" else _accent(p, "accent2", p["accent"])
        return {
            "defs": (
                f'<defs><filter id="tGlow" x="-20%" y="-30%" width="140%" height="160%">'
                f'<feGaussianBlur stdDeviation="{u * (0.010 if name != "glass" else 0.012):.1f}" result="b"/>'
                f'<feFlood flood-color="{color}" flood-opacity="0.85" result="c"/><feComposite in="c" in2="b" operator="in" result="g"/>'
                f'<feMerge><feMergeNode in="g"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>'
            ),
            "group_attrs": 'filter="url(#tGlow)"',
            "text_attrs": "",
            "back_attrs": "",
        }
    if name == "risograph":
        return {
            "defs": "",
            "group_attrs": "",
            "text_attrs": "",
            "back_attrs": f'transform="translate({u * 0.004:.1f} {u * 0.005:.1f})" fill="{p["accent"]}" fill-opacity="0.75"',
        }
    if name == "action":
        return {
            "defs": "",
            "group_attrs": 'transform="rotate(-1.5)"',
            "text_attrs": 'font-style="italic" stroke="#1e0d08" stroke-width="6" paint-order="stroke" stroke-linejoin="round"',
            "back_attrs": "",
        }
    if name == "isometric":
        return {
            "defs": "",
            "group_attrs": "",
            "text_attrs": "",
            "back_attrs": f'transform="translate({u * 0.006:.1f} {u * 0.007:.1f})" fill="{_shade(p["accent"], 0.55)}"',
        }
    if name == "clay":
        return {
            "defs": (
                f'<defs><filter id="tClay" x="-20%" y="-20%" width="140%" height="140%">'
                f'<feDropShadow dx="0" dy="{u * 0.008:.1f}" stdDeviation="{u * 0.006:.1f}" flood-color="#000000" flood-opacity="0.45"/>'
                f'<feTurbulence type="fractalNoise" baseFrequency="0.02" numOctaves="2" seed="8" result="n"/>'
                f'<feDisplacementMap in="SourceGraphic" in2="n" scale="{u * 0.004:.1f}"/></filter></defs>'
            ),
            "group_attrs": 'filter="url(#tClay)"',
            "text_attrs": "",
            "back_attrs": "",
        }
    if name == "watercolor":
        return {
            "defs": (
                f'<defs><filter id="tWash" x="-10%" y="-10%" width="120%" height="120%">'
                f'<feTurbulence type="fractalNoise" baseFrequency="0.03" numOctaves="2" seed="2" result="n"/>'
                f'<feDisplacementMap in="SourceGraphic" in2="n" scale="{u * 0.008:.1f}"/></filter></defs>'
            ),
            "group_attrs": 'filter="url(#tWash)"',
            "text_attrs": "",
            "back_attrs": "",
        }
    return {"defs": "", "group_attrs": "", "text_attrs": "", "back_attrs": ""}


def layer_depths(style: str) -> dict[str, float]:
    """Parallax depth per layer (1.0 = camera plane)."""
    fx = vector_styles.effects_for(style)
    if float(fx.get("parallax", 0) or 0) <= 0:
        return {"background": 1.0, "title": 1.0, "subtitle": 1.0}
    return {"background": 0.35, "title": 1.0, "subtitle": 1.12}


__all__: list[str] = ["background_look", "layer_depths", "look_name", "title_decor"]
