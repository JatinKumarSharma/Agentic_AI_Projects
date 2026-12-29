"""Minimal 3D math for the 3D character studio.

Vectors are 3-tuples. Matrices are 4x4 row-major 16-tuples.
Angle arguments are degrees unless the name ends with ``_rad``.
"""

from math import cos, radians, sin, sqrt, tan
from typing import Tuple

Vec3 = Tuple[float, float, float]
Mat4 = Tuple[float, ...]

IDENTITY: Mat4 = (
    1.0, 0.0, 0.0, 0.0,
    0.0, 1.0, 0.0, 0.0,
    0.0, 0.0, 1.0, 0.0,
    0.0, 0.0, 0.0, 1.0,
)


def v_add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_scale(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def v_dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def v_len(a: Vec3) -> float:
    return sqrt(v_dot(a, a))


def v_norm(a: Vec3) -> Vec3:
    length = v_len(a)
    if length < 1e-12:
        return (0.0, 0.0, 0.0)
    return (a[0] / length, a[1] / length, a[2] / length)


def v_lerp(a: Vec3, b: Vec3, t: float) -> Vec3:
    return (
        a[0] + (b[0] - a[0]) * t,
        a[1] + (b[1] - a[1]) * t,
        a[2] + (b[2] - a[2]) * t,
    )


def mat_mul(a: Mat4, b: Mat4) -> Mat4:
    out = [0.0] * 16
    for r in range(4):
        ra = r * 4
        a0, a1, a2, a3 = a[ra], a[ra + 1], a[ra + 2], a[ra + 3]
        for c in range(4):
            out[ra + c] = a0 * b[c] + a1 * b[4 + c] + a2 * b[8 + c] + a3 * b[12 + c]
    return tuple(out)


def transform4(m: Mat4, v: Vec3) -> Tuple[float, float, float, float]:
    x, y, z = v
    return (
        m[0] * x + m[1] * y + m[2] * z + m[3],
        m[4] * x + m[5] * y + m[6] * z + m[7],
        m[8] * x + m[9] * y + m[10] * z + m[11],
        m[12] * x + m[13] * y + m[14] * z + m[15],
    )


def transform_point(m: Mat4, v: Vec3) -> Vec3:
    x, y, z, w = transform4(m, v)
    if w != 0.0 and w != 1.0:
        return (x / w, y / w, z / w)
    return (x, y, z)


def transform_dir(m: Mat4, v: Vec3) -> Vec3:
    x, y, z = v
    return (
        m[0] * x + m[1] * y + m[2] * z,
        m[4] * x + m[5] * y + m[6] * z,
        m[8] * x + m[9] * y + m[10] * z,
    )


def translate(x: float, y: float, z: float) -> Mat4:
    return (
        1.0, 0.0, 0.0, x,
        0.0, 1.0, 0.0, y,
        0.0, 0.0, 1.0, z,
        0.0, 0.0, 0.0, 1.0,
    )


def scale(sx: float, sy: float, sz: float) -> Mat4:
    return (
        sx, 0.0, 0.0, 0.0,
        0.0, sy, 0.0, 0.0,
        0.0, 0.0, sz, 0.0,
        0.0, 0.0, 0.0, 1.0,
    )


def rotate_x(deg: float) -> Mat4:
    c, s = cos(radians(deg)), sin(radians(deg))
    return (
        1.0, 0.0, 0.0, 0.0,
        0.0, c, -s, 0.0,
        0.0, s, c, 0.0,
        0.0, 0.0, 0.0, 1.0,
    )


def rotate_y(deg: float) -> Mat4:
    c, s = cos(radians(deg)), sin(radians(deg))
    return (
        c, 0.0, s, 0.0,
        0.0, 1.0, 0.0, 0.0,
        -s, 0.0, c, 0.0,
        0.0, 0.0, 0.0, 1.0,
    )


def rotate_z(deg: float) -> Mat4:
    c, s = cos(radians(deg)), sin(radians(deg))
    return (
        c, -s, 0.0, 0.0,
        s, c, 0.0, 0.0,
        0.0, 0.0, 1.0, 0.0,
        0.0, 0.0, 0.0, 1.0,
    )


def rotate_euler(x_deg: float = 0.0, y_deg: float = 0.0, z_deg: float = 0.0) -> Mat4:
    """Intrinsic X then Y then Z rotation: R = Rz @ Ry @ Rx."""
    return mat_mul(rotate_z(z_deg), mat_mul(rotate_y(y_deg), rotate_x(x_deg)))


def compose(position: Vec3, rotation_euler: Vec3 = (0.0, 0.0, 0.0), scale_xyz: Vec3 = (1.0, 1.0, 1.0)) -> Mat4:
    t = translate(position[0], position[1], position[2])
    r = rotate_euler(rotation_euler[0], rotation_euler[1], rotation_euler[2])
    s = scale(scale_xyz[0], scale_xyz[1], scale_xyz[2])
    return mat_mul(t, mat_mul(r, s))


def look_at(eye: Vec3, target: Vec3, up: Vec3 = (0.0, 1.0, 0.0)) -> Mat4:
    forward = v_norm(v_sub(target, eye))
    side = v_norm(v_cross(forward, up))
    if v_len(side) < 1e-9:
        side = v_norm(v_cross(forward, (0.0, 0.0, 1.0)))
    true_up = v_cross(side, forward)
    return (
        side[0], side[1], side[2], -v_dot(side, eye),
        true_up[0], true_up[1], true_up[2], -v_dot(true_up, eye),
        -forward[0], -forward[1], -forward[2], v_dot(forward, eye),
        0.0, 0.0, 0.0, 1.0,
    )


def perspective(fov_y_deg: float, aspect: float, near: float = 0.05, far: float = 200.0) -> Mat4:
    f = 1.0 / tan(radians(fov_y_deg) / 2.0)
    nf = near - far
    return (
        f / aspect, 0.0, 0.0, 0.0,
        0.0, f, 0.0, 0.0,
        0.0, 0.0, (far + near) / nf, (2.0 * far * near) / nf,
        0.0, 0.0, -1.0, 0.0,
    )


def inverse(m: Mat4) -> Mat4:
    """General 4x4 inverse via Gauss-Jordan elimination."""
    aug = [
        [m[0], m[1], m[2], m[3], 1.0, 0.0, 0.0, 0.0],
        [m[4], m[5], m[6], m[7], 0.0, 1.0, 0.0, 0.0],
        [m[8], m[9], m[10], m[11], 0.0, 0.0, 1.0, 0.0],
        [m[12], m[13], m[14], m[15], 0.0, 0.0, 0.0, 1.0],
    ]
    for col in range(4):
        pivot = max(range(col, 4), key=lambda r: abs(aug[r][col]))
        if abs(aug[pivot][col]) < 1e-12:
            raise ValueError("Matrix is singular")
        if pivot != col:
            aug[col], aug[pivot] = aug[pivot], aug[col]
        pv = aug[col][col]
        row = aug[col]
        for j in range(8):
            row[j] /= pv
        for r in range(4):
            if r == col:
                continue
            factor = aug[r][col]
            if factor != 0.0:
                rr = aug[r]
                for j in range(8):
                    rr[j] -= factor * row[j]
    return tuple(aug[r][c] for r in range(4) for c in range(4, 8))


def matrix_equals(a: Mat4, b: Mat4, eps: float = 1e-6) -> bool:
    return all(abs(x - y) <= eps for x, y in zip(a, b))
