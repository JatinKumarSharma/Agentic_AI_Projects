"""Pure-Python software rasterizer: z-buffered, flat-shaded triangles."""

from math import sqrt
from typing import Dict, List, Sequence, Tuple

from .camera import Camera
from .math3d import Mat4, Vec3, mat_mul, transform4, v_cross, v_sub
from .material import Material

RGB = Tuple[int, int, int]
GROUND_LIGHT: Vec3 = (-0.4, 0.8, 0.7)
GROUND_MATERIAL = "__ground"
SHADOW_MATERIAL = "__shadow"


def _norm3(v: Sequence[float]) -> Tuple[float, float, float]:
    length = sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if length < 1e-12:
        return (0.0, 0.0, 1.0)
    return (v[0] / length, v[1] / length, v[2] / length)


def _hull2d(points: Sequence[Tuple[float, float]]) -> List[Tuple[float, float]]:
    pts = sorted({(round(x, 4), round(z, 4)) for x, z in points})
    if len(pts) < 3:
        return []

    def cross(o: Tuple[float, float], a: Tuple[float, float], b: Tuple[float, float]) -> float:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: List[Tuple[float, float]] = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper: List[Tuple[float, float]] = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def with_ground(
    vertices: Sequence[Vec3],
    faces: Sequence[Sequence[int]],
    face_materials: Sequence[str],
    materials: Dict[str, Material],
    ground_y: float = 0.0,
    half_extent: float = 120.0,
    cells: int = 20,
    ground_color: str = "#6d7b66",
    shadow_color: str = "#3d473c",
    shadows: bool = True,
    light_dir: Vec3 = GROUND_LIGHT,
    groups: Sequence[Tuple[int, int]] | None = None,
) -> Tuple[List[Vec3], List[Sequence[int]], List[str], Dict[str, Material]]:
    """Copy the geometry and add a tiled ground plane plus projected shadows.

    The ground is split into tiles so triangles behind the camera are culled per tile
    instead of dropping the whole plane. Shadows are the faces facing the light
    projected along the light direction onto the ground.
    """
    out_vertices: List[Vec3] = list(vertices)
    out_faces: List[Sequence[int]] = list(faces)
    out_face_materials: List[str] = list(face_materials)
    out_materials: Dict[str, Material] = dict(materials)
    out_materials[GROUND_MATERIAL] = Material(name=GROUND_MATERIAL, color=ground_color)
    out_materials[SHADOW_MATERIAL] = Material(name=SHADOW_MATERIAL, color=shadow_color)

    cells = max(1, int(cells))
    step = 2.0 * half_extent / cells
    base = len(out_vertices)
    cols = cells + 1
    for j in range(cols):
        z = -half_extent + j * step
        for i in range(cols):
            out_vertices.append((-half_extent + i * step, ground_y, z))
    for j in range(cells):
        for i in range(cells):
            a = base + j * cols + i
            b = a + 1
            c = a + cols
            d = c + 1
            out_faces.append((a, c, b))
            out_faces.append((b, c, d))
            out_face_materials.extend([GROUND_MATERIAL, GROUND_MATERIAL])

    light = _norm3(light_dir)
    if not shadows or light[1] <= 1e-6:
        return out_vertices, out_faces, out_face_materials, out_materials

    eps = 0.02
    if groups is not None:
        for start, end in groups:
            if end - start < 4:
                continue
            points: List[Tuple[float, float]] = []
            for vi in range(start, end):
                v = vertices[vi]
                t = (v[1] - ground_y) / light[1]
                if t < 0.0:
                    t = 0.0
                points.append((v[0] - light[0] * t, v[2] - light[2] * t))
            hull = _hull2d(points)
            if len(hull) < 3:
                continue
            start_index = len(out_vertices)
            out_vertices.extend((x, ground_y + eps, z) for x, z in reversed(hull))
            out_faces.append(tuple(range(start_index, start_index + len(hull))))
            out_face_materials.append(SHADOW_MATERIAL)
        return out_vertices, out_faces, out_face_materials, out_materials

    for fi, face in enumerate(faces):
        if len(face) < 3:
            continue
        wa, wb, wc = vertices[face[0]], vertices[face[1]], vertices[face[2]]
        ab = (wb[0] - wa[0], wb[1] - wa[1], wb[2] - wa[2])
        ac = (wc[0] - wa[0], wc[1] - wa[1], wc[2] - wa[2])
        n = (
            ab[1] * ac[2] - ab[2] * ac[1],
            ab[2] * ac[0] - ab[0] * ac[2],
            ab[0] * ac[1] - ab[1] * ac[0],
        )
        if n[0] * light[0] + n[1] * light[1] + n[2] * light[2] <= 0.0:
            continue
        if all(vertices[vi][1] <= ground_y for vi in face):
            continue
        projected: List[Tuple[float, float, float]] = []
        for vi in face:
            v = vertices[vi]
            t = (v[1] - ground_y) / light[1]
            if t < 0.0:
                t = 0.0
            projected.append((v[0] - light[0] * t, ground_y + eps, v[2] - light[2] * t))
        p0, p1, p2 = projected[0], projected[1], projected[2]
        e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
        e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
        ny = e1[2] * e2[0] - e1[0] * e2[2]
        if abs(ny) < 1e-9:
            continue
        if ny < 0.0:
            projected.reverse()
        start = len(out_vertices)
        out_vertices.extend(projected)
        out_faces.append(tuple(range(start, start + len(projected))))
        out_face_materials.append(SHADOW_MATERIAL)
    return out_vertices, out_faces, out_face_materials, out_materials


def _clip_near(poly: List[Tuple[Vec3, Tuple[float, float, float, float]]], near: float) -> List[Tuple[Vec3, Tuple[float, float, float, float]]]:
    """Clip a polygon of (world, clip) vertices against the camera near plane (w >= near)."""
    out = []
    count = len(poly)
    for i in range(count):
        wa, ca = poly[i]
        wb, cb = poly[(i + 1) % count]
        ina = ca[3] >= near
        inb = cb[3] >= near
        if ina:
            out.append((wa, ca))
        if ina != inb:
            t = (near - ca[3]) / (cb[3] - ca[3])
            world = (
                wa[0] + t * (wb[0] - wa[0]),
                wa[1] + t * (wb[1] - wa[1]),
                wa[2] + t * (wb[2] - wa[2]),
            )
            clipped = (
                ca[0] + t * (cb[0] - ca[0]),
                ca[1] + t * (cb[1] - ca[1]),
                ca[2] + t * (cb[2] - ca[2]),
                near,
            )
            out.append((world, clipped))
    return out


def _fill_triangle(
    buffer: bytearray,
    zbuf: List[float],
    width: int,
    height: int,
    ax: float, ay: float, inv_wa: float,
    bx: float, by: float, inv_wb: float,
    cx: float, cy: float, inv_wc: float,
    color: RGB,
    alpha: float = 1.0,
) -> None:
    signed_area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    if abs(signed_area) < 1e-9:
        return

    minx = max(0, int(min(ax, bx, cx)))
    maxx = min(width - 1, int(max(ax, bx, cx)) + 1)
    miny = max(0, int(min(ay, by, cy)))
    maxy = min(height - 1, int(max(ay, by, cy)) + 1)
    if minx > maxx or miny > maxy:
        return

    sgn = 1.0 if signed_area > 0.0 else -1.0
    area_abs = abs(signed_area)

    # Edge functions (scaled by sgn so they are non-negative inside):
    # e0 is the edge BC (weight of A), e1 is CA (weight of B).
    e0x = -(cy - by) * sgn
    e0y = (cx - bx) * sgn
    e1x = -(ay - cy) * sgn
    e1y = (ax - cx) * sgn

    red_i, green_i, blue_i = color
    opaque = alpha >= 0.999
    keep = 1.0 - alpha
    px0 = minx + 0.5
    py0 = miny + 0.5
    row0 = (px0 - bx) * e0x + (py0 - by) * e0y
    row1 = (px0 - cx) * e1x + (py0 - cy) * e1y
    for py_i in range(miny, maxy + 1):
        idx = py_i * width + minx
        w0 = row0
        w1 = row1
        for px_i in range(minx, maxx + 1):
            if w0 >= 0.0 and w1 >= 0.0 and (w0 + w1) <= area_abs:
                w2 = area_abs - w0 - w1
                inv_w = (w0 * inv_wa + w1 * inv_wb + w2 * inv_wc) / area_abs
                if inv_w > zbuf[idx]:
                    o = idx * 3
                    if opaque:
                        zbuf[idx] = inv_w
                        buffer[o] = red_i
                        buffer[o + 1] = green_i
                        buffer[o + 2] = blue_i
                    else:
                        buffer[o] = int(buffer[o] * keep + red_i * alpha + 0.5)
                        buffer[o + 1] = int(buffer[o + 1] * keep + green_i * alpha + 0.5)
                        buffer[o + 2] = int(buffer[o + 2] * keep + blue_i * alpha + 0.5)
            idx += 1
            w0 += e0x
            w1 += e1x
        row0 += e0y
        row1 += e1y


def render_scene(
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
    """Rasterize a mesh into an RGB byte buffer (width * height * 3)."""
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive")
    aspect = width / float(height)
    view = camera.view_matrix()
    proj = camera.projection_matrix(aspect)
    vp: Mat4 = mat_mul(proj, view)
    eye = camera.position
    light = _norm3(light_dir)

    buffer = bytearray(bytes(background) * (width * height))
    zbuf = [0.0] * (width * height)  # 1/w: bigger means nearer to the camera
    mat_cache: Dict[str, Tuple[RGB, float]] = {}
    for name, material in materials.items():
        rgb = material.rgb()
        alpha = max(0.0, min(1.0, float(getattr(material, "opacity", 1.0))))
        mat_cache[name] = ((int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255)), alpha)

    clip: List[Tuple[float, float, float, float]] = [transform4(vp, v) for v in vertices]
    transparent: List[Tuple[float, Sequence[int], RGB, float]] = []

    def _draw_face(face: Sequence[int], base: RGB, alpha: float) -> None:
        for k in range(1, len(face) - 1):
            ia, ib, ic = face[0], face[k], face[k + 1]
            ca, cb, cc = clip[ia], clip[ib], clip[ic]
            wa, wb, wc = vertices[ia], vertices[ib], vertices[ic]
            n = v_cross(v_sub(wb, wa), v_sub(wc, wa))
            if n[0] * n[0] + n[1] * n[1] + n[2] * n[2] < 1e-18:
                continue
            to_eye = v_sub(eye, wa)
            if n[0] * to_eye[0] + n[1] * to_eye[1] + n[2] * to_eye[2] <= 0.0:
                continue  # back-facing
            nn = _norm3(n)
            diffuse = nn[0] * light[0] + nn[1] * light[1] + nn[2] * light[2]
            if diffuse < 0.0:
                diffuse = 0.0
            shade = ambient + intensity * diffuse
            if shade > 1.0:
                shade = 1.0
            color = (int(base[0] * shade), int(base[1] * shade), int(base[2] * shade))

            near = camera.near
            if ca[3] >= near and cb[3] >= near and cc[3] >= near:
                pieces = [((wa, ca), (wb, cb), (wc, cc))]
            else:
                poly = _clip_near([(wa, ca), (wb, cb), (wc, cc)], near)
                if len(poly) < 3:
                    continue
                pieces = [(poly[0], poly[i], poly[i + 1]) for i in range(1, len(poly) - 1)]

            for (_, pca), (_, pcb), (_, pcc) in pieces:
                ax = (pca[0] / pca[3] * 0.5 + 0.5) * width
                ay = (1.0 - (pca[1] / pca[3] * 0.5 + 0.5)) * height
                bx = (pcb[0] / pcb[3] * 0.5 + 0.5) * width
                by = (1.0 - (pcb[1] / pcb[3] * 0.5 + 0.5)) * height
                cx = (pcc[0] / pcc[3] * 0.5 + 0.5) * width
                cy = (1.0 - (pcc[1] / pcc[3] * 0.5 + 0.5)) * height
                _fill_triangle(
                    buffer, zbuf, width, height,
                    ax, ay, 1.0 / pca[3],
                    bx, by, 1.0 / pcb[3],
                    cx, cy, 1.0 / pcc[3],
                    color,
                    alpha,
                )

    for fi, face in enumerate(faces):
        material_name = face_materials[fi] if fi < len(face_materials) else "default"
        base, alpha = mat_cache.get(material_name, ((204, 204, 204), 1.0))
        if alpha >= 0.999:
            _draw_face(face, base, alpha)
        elif alpha > 0.0:
            cx = sum(vertices[i][0] for i in face) / len(face) - eye[0]
            cy = sum(vertices[i][1] for i in face) / len(face) - eye[1]
            cz = sum(vertices[i][2] for i in face) / len(face) - eye[2]
            transparent.append((cx * cx + cy * cy + cz * cz, face, base, alpha))
    transparent.sort(key=lambda item: item[0], reverse=True)
    for _, face, base, alpha in transparent:
        _draw_face(face, base, alpha)
    return bytes(buffer)
