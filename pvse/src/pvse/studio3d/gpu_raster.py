"""PyTorch rasterizer: the same flat-shaded z-buffer as raster.render_scene, on GPU or CPU.

Output is byte-for-byte the RGB frame buffer of ``render_scene`` (float64 on CPU torch
matches the Python arithmetic; float32 on CUDA may differ by one step at a handful of
edge pixels). PyTorch is optional: without it this module falls back to the pure-Python
rasterizer. ``PVSE_RENDER_DEVICE`` selects ``cpu`` (pure Python, default), ``auto``
(torch CUDA if available, else torch CPU, else pure Python) or ``cuda``.
"""

from __future__ import annotations

import os
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .camera import Camera
from .material import Material
from .math3d import Mat4, Vec3, mat_mul
from .raster import _clip_near, _norm3, render_scene

RGB = Tuple[int, int, int]

_TORCH = None
_TORCH_LOADED = False
_DISABLED_REASON: Optional[str] = None


def _torch() -> Any:
    global _TORCH, _TORCH_LOADED
    if not _TORCH_LOADED:
        _TORCH_LOADED = True
        try:
            import torch

            _TORCH = torch
        except Exception:
            _TORCH = None
    return _TORCH


def reset_device_cache() -> None:
    global _DISABLED_REASON
    _DISABLED_REASON = None


def torch_device(preference: Optional[str] = None) -> Optional[str]:
    """Torch device to render on, or None to use the pure-Python rasterizer."""
    if _DISABLED_REASON is not None:
        return None
    raw = preference if preference is not None else os.environ.get("PVSE_RENDER_DEVICE")
    pref = (raw or "").strip().lower()
    if pref in ("", "off", "none", "python", "pure", "cpu-python"):
        return None
    torch = _torch()
    if torch is None:
        return None
    try:
        cuda = bool(torch.cuda.is_available())
    except Exception:
        cuda = False
    if pref in ("auto", "cuda", "gpu"):
        return "cuda" if cuda else "cpu"
    if pref == "cpu":
        return "cpu"
    return None


def gpu_device() -> Optional[str]:
    """Device that per-frame rendering will use right now, or None for pure Python."""
    return torch_device()


def _batch_budget(td: Any) -> int:
    return 1_000_000 if td.type == "cuda" else 250_000


def _screen(c: Any, width: int, height: int) -> tuple[Any, Any, Any]:
    x = (c[:, 0] / c[:, 3] * 0.5 + 0.5) * width
    y = (1.0 - (c[:, 1] / c[:, 3] * 0.5 + 0.5)) * height
    inv = 1.0 / c[:, 3]
    return x, y, inv


def _fill_batch(
    torch: Any,
    td: Any,
    ax: Any, ay: Any, aiw: Any, bx: Any, by: Any, biw: Any, cx: Any, cy: Any, ciw: Any, col: Any, tri_order: Any,
    zbuf: Any,
    ord_buf: Any,
    color_buf: Any,
    width: int,
    height: int,
) -> None:
    """Rasterize triangles in batches (sorted by bbox size) into zbuf/color_buf."""
    signed_area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    valid = torch.isfinite(signed_area) & (signed_area.abs() >= 1e-9)
    if not bool(valid.any()):
        return
    ax, ay, aiw = ax[valid], ay[valid], aiw[valid]
    bx, by, biw = bx[valid], by[valid], biw[valid]
    cx, cy, ciw = cx[valid], cy[valid], ciw[valid]
    col = col[valid]
    signed_area = signed_area[valid]
    tri_order = tri_order[valid]

    def _trunc(v: Any) -> Any:
        return v.trunc().to(torch.long)

    minx = torch.maximum(_trunc(torch.minimum(torch.minimum(ax, bx), cx)), torch.zeros_like(ax, dtype=torch.long)).clamp(max=width - 1)
    maxx = (_trunc(torch.maximum(torch.maximum(ax, bx), cx)) + 1).clamp(min=0, max=width - 1)
    miny = torch.maximum(_trunc(torch.minimum(torch.minimum(ay, by), cy)), torch.zeros_like(ay, dtype=torch.long)).clamp(max=height - 1)
    maxy = (_trunc(torch.maximum(torch.maximum(ay, by), cy)) + 1).clamp(min=0, max=height - 1)
    keep = (minx <= maxx) & (miny <= maxy)
    if not bool(keep.any()):
        return
    ax, ay, aiw = ax[keep], ay[keep], aiw[keep]
    bx, by, biw = bx[keep], by[keep], biw[keep]
    cx, cy, ciw = cx[keep], cy[keep], ciw[keep]
    col = col[keep]
    signed_area = signed_area[keep]
    tri_order = tri_order[keep]
    minx, maxx, miny, maxy = minx[keep], maxx[keep], miny[keep], maxy[keep]

    sgn = torch.where(signed_area > 0.0, torch.ones_like(signed_area), -torch.ones_like(signed_area))
    area_abs = signed_area.abs()
    e0x = -(cy - by) * sgn
    e0y = (cx - bx) * sgn
    e1x = -(ay - cy) * sgn
    e1y = (ax - cx) * sgn

    w_idx = (maxx - minx + 1)
    h_idx = (maxy - miny + 1)
    pixels = (w_idx * h_idx).cpu().tolist()
    order = sorted(range(len(pixels)), key=pixels.__getitem__)
    budget = _batch_budget(td)

    batch: List[int] = []
    max_w = 0
    max_h = 0
    for t in order:
        w = int(w_idx[t].item())
        h = int(h_idx[t].item())
        nw = max(max_w, w)
        nh = max(max_h, h)
        if batch and (len(batch) + 1) * nw * nh > budget:
            _draw_batch(torch, td, batch, max_w, max_h, ax, ay, aiw, bx, by, biw, cx, cy, ciw, col, tri_order,
                        area_abs, e0x, e0y, e1x, e1y, minx, maxx, miny, maxy, zbuf, ord_buf, color_buf, width, height)
            batch = []
            nw, nh = w, h
        batch.append(t)
        max_w, max_h = nw, nh
    if batch:
        _draw_batch(torch, td, batch, max_w, max_h, ax, ay, aiw, bx, by, biw, cx, cy, ciw, col, tri_order,
                    area_abs, e0x, e0y, e1x, e1y, minx, maxx, miny, maxy, zbuf, ord_buf, color_buf, width, height)


def _draw_batch(
    torch: Any, td: Any, ids: Any, max_w: Any, max_h: Any,
    ax: Any, ay: Any, aiw: Any, bx: Any, by: Any, biw: Any, cx: Any, cy: Any, ciw: Any, col: Any, order: Any,
    area_abs: Any, e0x: Any, e0y: Any, e1x: Any, e1y: Any, minx: Any, maxx: Any, miny: Any, maxy: Any,
    zbuf: Any, ord_buf: Any, color_buf: Any, width: int, height: int,
) -> None:
    n = len(ids)
    idx_t = torch.tensor(ids, dtype=torch.long, device=td)
    ox = torch.arange(max_w, device=td)
    oy = torch.arange(max_h, device=td)
    xmin = minx[idx_t]
    ymin = miny[idx_t]
    cols = (xmin[:, None] + ox[None, :]).clamp(max=width - 1)
    rows = (ymin[:, None] + oy[None, :]).clamp(max=height - 1)
    px = (xmin[:, None, None] + ox[None, :, None] + 0.5)
    py = (ymin[:, None, None] + oy[None, None, :] + 0.5)
    in_box = (
        (ox[None, :, None] <= (maxx[idx_t] - xmin)[:, None, None])
        & (oy[None, None, :] <= (maxy[idx_t] - ymin)[:, None, None])
    )
    bx_n = bx[idx_t][:, None, None]
    by_n = by[idx_t][:, None, None]
    cx_n = cx[idx_t][:, None, None]
    cy_n = cy[idx_t][:, None, None]
    w0 = (px - bx_n) * e0x[idx_t][:, None, None] + (py - by_n) * e0y[idx_t][:, None, None]
    w1 = (px - cx_n) * e1x[idx_t][:, None, None] + (py - cy_n) * e1y[idx_t][:, None, None]
    area = area_abs[idx_t][:, None, None]
    inside = in_box & (w0 >= 0.0) & (w1 >= 0.0) & ((w0 + w1) <= area)
    if not bool(inside.any()):
        return
    w2 = area - w0 - w1
    inv_w = (w0 * aiw[idx_t][:, None, None] + w1 * biw[idx_t][:, None, None] + w2 * ciw[idx_t][:, None, None]) / area
    # pixel index = row * width + col, broadcast to (n, max_w, max_h)
    pix_idx = rows[:, None, :] * width + cols[:, :, None]
    flat_idx = pix_idx[inside]
    flat_inv = inv_w[inside]
    channels = col.shape[-1]
    flat_col = col[idx_t][:, None, None, :].expand(n, max_w, max_h, channels)[inside]
    flat_ord = order[idx_t][:, None, None].expand(n, max_w, max_h)[inside]

    # Nearest candidate in this batch per pixel; equal depth goes to the earliest triangle,
    # like the sequential CPU rasterizer (strict ">" overwrite).
    zmax = torch.zeros_like(zbuf)
    zmax.scatter_reduce_(0, flat_idx, flat_inv, reduce="amax", include_self=False)
    top = flat_inv == zmax[flat_idx]
    top_idx = flat_idx[top]
    min_ord = torch.full_like(zbuf, 1 << 62, dtype=torch.long)
    min_ord.scatter_reduce_(0, top_idx, flat_ord[top], reduce="amin", include_self=False)
    best = top & (flat_ord == min_ord[flat_idx])

    prev_d = zbuf[flat_idx]
    prev_o = ord_buf[flat_idx]
    take = best & ((flat_inv > prev_d) | ((flat_inv == prev_d) & (flat_ord < prev_o)))
    if not bool(take.any()):
        return
    win_idx = flat_idx[take]
    zbuf[win_idx] = flat_inv[take]
    ord_buf[win_idx] = flat_ord[take]
    color_buf[win_idx] = flat_col[take].to(torch.uint8)


def _render_pass(
    torch: Any, td: Any, dtype: Any, verts: Any, tris: Any, tri_colors: Any, tri_alphas: Any, camera: Any, width: int, height: int,
    background: Any, light: Any, ambient: Any, intensity: Any, vp: Any,
) -> Tuple[Any, Any]:
    """One z-buffered pass; returns (zbuf, rgba) numpy arrays (pixels, 4)."""
    import numpy as np

    if not tris:
        return np.zeros(width * height, dtype=np.float64), np.zeros((width * height, 4), dtype=np.uint8)
    tri_idx = torch.tensor(tris, dtype=torch.long, device=td)
    ia, ib, ic = tri_idx[:, 0], tri_idx[:, 1], tri_idx[:, 2]
    va, vb, vc = verts[ia], verts[ib], verts[ic]
    n = torch.cross(vb - va, vc - va, dim=1)
    n2 = (n * n).sum(1)
    eye_t = torch.tensor(camera.position, dtype=dtype, device=td)
    front = (n * (eye_t - va)).sum(1) > 0.0
    keep = (n2 >= 1e-18) & front
    if not bool(keep.any()):
        return np.zeros(width * height, dtype=np.float64), np.zeros((width * height, 4), dtype=np.uint8)
    kept_ids = keep.nonzero(as_tuple=False).flatten().cpu().tolist()
    ia, ib, ic = ia[keep], ib[keep], ic[keep]
    n = n[keep]
    n2 = n2[keep]

    length = torch.sqrt(n2)
    normal = n / length.clamp(min=1e-300)[:, None]
    normal = torch.where((length < 1e-12)[:, None], torch.tensor((0.0, 0.0, 1.0), dtype=dtype, device=td), normal)
    light_t = torch.tensor(light, dtype=dtype, device=td)
    diffuse = (normal * light_t).sum(1).clamp(min=0.0)
    shade = (ambient + intensity * diffuse).clamp(max=1.0)
    base_t = torch.tensor([tri_colors[i] for i in kept_ids], dtype=dtype, device=td)
    alpha_t = torch.tensor([tri_alphas[i] for i in kept_ids], dtype=dtype, device=td)[:, None]
    col = (base_t * shade[:, None]).to(torch.int64).clamp(0, 255)
    col = torch.cat([col, (alpha_t * 255.0).to(torch.int64).clamp(0, 255)], dim=1)

    vp_t = torch.tensor(vp, dtype=dtype, device=td).reshape(4, 4)
    ones = torch.ones((verts.shape[0], 1), dtype=dtype, device=td)
    clip = torch.cat([verts, ones], dim=1) @ vp_t.T
    ca, cb, cc = clip[ia], clip[ib], clip[ic]
    near = float(camera.near)
    inside = (ca[:, 3] >= near) & (cb[:, 3] >= near) & (cc[:, 3] >= near)

    fast = inside.nonzero(as_tuple=False).flatten()
    parts: List[Tuple[torch.Tensor, ...]] = []
    if fast.numel() > 0:
        ax, ay, aiw = _screen(ca[fast], width, height)
        bx, by, biw = _screen(cb[fast], width, height)
        cx, cy, ciw = _screen(cc[fast], width, height)
        parts.append((ax, ay, aiw, bx, by, biw, cx, cy, ciw, col[fast], fast))

    partial = (~inside).nonzero(as_tuple=False).flatten()
    if partial.numel() > 0:
        pva = va[partial].cpu().tolist()
        pvb = vb[partial].cpu().tolist()
        pvc = vc[partial].cpu().tolist()
        pca = ca[partial].cpu().tolist()
        pcb = cb[partial].cpu().tolist()
        pcc = cc[partial].cpu().tolist()
        pcol = col[partial].cpu().tolist()
        pord = partial.cpu().tolist()
        rows: List[Tuple[float, ...]] = []
        cols: List[Tuple[int, int, int, int]] = []
        ords: List[int] = []
        for t in range(len(pva)):
            poly = _clip_near(
                [(tuple(pva[t]), tuple(pca[t])), (tuple(pvb[t]), tuple(pcb[t])), (tuple(pvc[t]), tuple(pcc[t]))],
                near,
            )
            if len(poly) < 3:
                continue
            for k in range(1, len(poly) - 1):
                tri = (poly[0][1], poly[k][1], poly[k + 1][1])
                vals: List[float] = []
                for c in tri:
                    wv = c[3]
                    vals.extend([
                        (c[0] / wv * 0.5 + 0.5) * width,
                        (1.0 - (c[1] / wv * 0.5 + 0.5)) * height,
                        1.0 / wv,
                    ])
                rows.append(tuple(vals))
                col_row = pcol[t]
                cols.append((int(col_row[0]), int(col_row[1]), int(col_row[2]), int(col_row[3])))
                ords.append(int(pord[t]))
        if rows:
            e = torch.tensor(rows, dtype=dtype, device=td)
            ec = torch.tensor(cols, dtype=torch.int64, device=td)
            eo = torch.tensor(ords, dtype=torch.long, device=td)
            parts.append((e[:, 0], e[:, 1], e[:, 2], e[:, 3], e[:, 4], e[:, 5],
                          e[:, 6], e[:, 7], e[:, 8], ec, eo))

    if not parts:
        return np.zeros(width * height, dtype=np.float64), np.zeros((width * height, 4), dtype=np.uint8)

    ax = torch.cat([p[0] for p in parts])
    ay = torch.cat([p[1] for p in parts])
    aiw = torch.cat([p[2] for p in parts])
    bx = torch.cat([p[3] for p in parts])
    by = torch.cat([p[4] for p in parts])
    biw = torch.cat([p[5] for p in parts])
    cx = torch.cat([p[6] for p in parts])
    cy = torch.cat([p[7] for p in parts])
    ciw = torch.cat([p[8] for p in parts])
    col_all = torch.cat([p[9] for p in parts])
    ord_all = torch.cat([p[10] for p in parts])

    zbuf = torch.zeros(width * height, dtype=dtype, device=td)
    ord_buf = torch.full((width * height,), 1 << 62, dtype=torch.long, device=td)
    color_buf = torch.zeros((width * height, 4), dtype=torch.uint8, device=td)
    _fill_batch(torch, td, ax, ay, aiw, bx, by, biw, cx, cy, ciw, col_all, ord_all, zbuf, ord_buf, color_buf, width, height)
    return zbuf.cpu().numpy(), color_buf.cpu().numpy()


def render_scene_torch(
    vertices: Sequence[Vec3],
    faces: Sequence[Sequence[int]],
    face_materials: Sequence[str],
    materials: Dict[str, Material],
    camera: Camera,
    width: int,
    height: int,
    background: RGB = (18, 20, 28),
    light_dir: Vec3 = (-0.4, 0.8, 0.7),
    ambient: float = 0.35,
    intensity: float = 0.75,
    device: Optional[str] = None,
) -> bytes:
    """Rasterize a mesh with PyTorch into an RGB byte buffer (same output contract as raster.render_scene)."""
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive")
    torch = _torch()
    if torch is None:
        raise RuntimeError("PyTorch is not installed")
    dev = device or "auto"
    td = torch.device(dev)
    dtype = torch.float32 if td.type == "cuda" else torch.float64

    aspect = width / float(height)
    vp: Mat4 = mat_mul(camera.projection_matrix(aspect), camera.view_matrix())
    light = _norm3(light_dir)

    mat_cache: Dict[str, Tuple[RGB, float]] = {}
    for name, material in materials.items():
        rgb = material.rgb()
        alpha = max(0.0, min(1.0, float(getattr(material, "opacity", 1.0))))
        mat_cache[name] = ((int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255)), alpha)

    opaque_tris: List[Tuple[int, int, int]] = []
    opaque_colors: List[RGB] = []
    opaque_alphas: List[float] = []
    clear_tris: List[Tuple[int, int, int]] = []
    clear_colors: List[RGB] = []
    clear_alphas: List[float] = []
    for fi, face in enumerate(faces):
        if len(face) < 3:
            continue
        base, alpha = mat_cache.get(face_materials[fi] if fi < len(face_materials) else "default", ((204, 204, 204), 1.0))
        if alpha <= 0.0:
            continue
        if alpha >= 0.999:
            tris, colors, alphas = opaque_tris, opaque_colors, opaque_alphas
        else:
            tris, colors, alphas = clear_tris, clear_colors, clear_alphas
        for k in range(1, len(face) - 1):
            tris.append((face[0], face[k], face[k + 1]))
            colors.append(base)
            alphas.append(alpha)

    import numpy as np

    out = np.empty((width * height, 3), dtype=np.uint8)
    out[:] = background
    if not opaque_tris and not clear_tris:
        return out.tobytes()

    verts = torch.tensor(vertices, dtype=dtype, device=td)
    opaque_z = np.zeros(width * height, dtype=np.float64)
    if opaque_tris:
        opaque_z, opaque_rgba = _render_pass(
            torch, td, dtype, verts, opaque_tris, opaque_colors, opaque_alphas, camera, width, height,
            background, light, ambient, intensity, vp,
        )
        mask = opaque_z > 0.0
        out[mask] = opaque_rgba[mask, :3]
    if clear_tris:
        clear_z, clear_rgba = _render_pass(
            torch, td, dtype, verts, clear_tris, clear_colors, clear_alphas, camera, width, height,
            background, light, ambient, intensity, vp,
        )
        mask = (clear_z > opaque_z) & (clear_rgba[:, 3] > 0)
        if bool(mask.any()):
            a = clear_rgba[mask, 3].astype(np.float32) / 255.0
            base_px = out[mask].astype(np.float32)
            blended = base_px * (1.0 - a[:, None]) + clear_rgba[mask, :3].astype(np.float32) * a[:, None]
            out[mask] = np.clip(blended + 0.5, 0, 255).astype(np.uint8)
    return out.tobytes()


def render_scene_fast(
    vertices: Sequence[Vec3],
    faces: Sequence[Sequence[int]],
    face_materials: Sequence[str],
    materials: Dict[str, Material],
    camera: Camera,
    width: int,
    height: int,
    background: RGB = (18, 20, 28),
    light_dir: Vec3 = (-0.4, 0.8, 0.7),
    ambient: float = 0.35,
    intensity: float = 0.75,
) -> bytes:
    """Render with the torch rasterizer when PVSE_RENDER_DEVICE selects one, else pure Python."""
    global _DISABLED_REASON
    device = gpu_device()
    if device is not None:
        try:
            return render_scene_torch(
                vertices, faces, face_materials, materials, camera, width, height,
                background=background, light_dir=light_dir, ambient=ambient,
                intensity=intensity, device=device,
            )
        except Exception as exc:  # noqa: BLE001
            if os.environ.get("PVSE_RENDER_STRICT"):
                raise
            _DISABLED_REASON = f"{type(exc).__name__}: {exc}"
            print(f"[pvse] torch rasterizer failed ({_DISABLED_REASON}); using pure Python", file=sys.stderr)
    return render_scene(
        vertices, faces, face_materials, materials, camera, width, height,
        background=background, light_dir=light_dir, ambient=ambient, intensity=intensity,
    )
