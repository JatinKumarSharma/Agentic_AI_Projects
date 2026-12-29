"""Procedural mesh primitives, all Y-up and centred at the origin."""

from math import cos, pi, sin
from typing import Any, List, Tuple

from .math3d import Vec3
from .mesh import Mesh

ProfilePoint = Tuple[float, float]  # (radius, y)


def lathe(profile: List[ProfilePoint], seg: int = 16, material: str = "default") -> Mesh:
    """Revolve a (radius, y) profile around the Y axis.

    Profile points should be ordered bottom to top. A radius of 0 becomes a single
    pole vertex. Faces are counter-clockwise seen from outside.
    """
    vertices: List[Vec3] = []
    rings: List[List[int]] = []
    for radius, y in profile:
        if radius <= 1e-12:
            idx = len(vertices)
            vertices.append((0.0, y, 0.0))
            rings.append([idx] * seg)
        else:
            ring: List[int] = []
            for j in range(seg):
                theta = 2.0 * pi * j / seg
                vertices.append((radius * sin(theta), y, radius * cos(theta)))
                ring.append(len(vertices) - 1)
            rings.append(ring)

    faces: List[Tuple[int, ...]] = []
    for i in range(len(profile) - 1):
        lower = rings[i]
        upper = rings[i + 1]
        lower_pole = profile[i][0] <= 1e-12
        upper_pole = profile[i + 1][0] <= 1e-12
        for j in range(seg):
            jn = (j + 1) % seg
            if lower_pole and upper_pole:
                continue
            if lower_pole:
                faces.append((lower[0], upper[jn], upper[j]))
            elif upper_pole:
                faces.append((lower[j], lower[jn], upper[0]))
            else:
                faces.append((lower[j], lower[jn], upper[jn], upper[j]))
    return Mesh(vertices=vertices, faces=faces, material=material).ensure_outward()


def ellipsoid(rx: float, ry: float, rz: float, seg: int = 16, rings: int = 10,
              material: str = "default") -> Mesh:
    """An ellipsoid with radii rx, ry, rz along X, Y, Z."""
    profile: List[ProfilePoint] = []
    for i in range(0, rings + 1):
        phi = -pi / 2.0 + pi * i / rings
        profile.append((cos(phi), ry * sin(phi)))
    unit = lathe(profile, seg=seg, material=material)
    vertices = [(v[0] * rx, v[1], v[2] * rz) for v in unit.vertices]
    return Mesh(vertices=vertices, faces=list(unit.faces), material=material)


def sphere(radius: float, seg: int = 16, rings: int = 10, material: str = "default") -> Mesh:
    return ellipsoid(radius, radius, radius, seg=seg, rings=rings, material=material)


def capsule(radius: float, length: float, seg: int = 16, rings: int = 4,
            material: str = "default") -> Mesh:
    """Capsule along Y; total height is length + 2 * radius."""
    half = length / 2.0
    profile: List[ProfilePoint] = [(0.0, -half - radius)]
    for i in range(1, rings + 1):
        a = (pi / 2.0) * i / rings
        profile.append((radius * sin(a), -half - radius * cos(a)))
    for i in range(0, rings + 1):
        a = (pi / 2.0) * i / rings
        profile.append((radius * cos(a), half + radius * sin(a)))
    return lathe(profile, seg=seg, material=material)


def cylinder(radius: float, height: float, seg: int = 16, material: str = "default") -> Mesh:
    half = height / 2.0
    profile: List[ProfilePoint] = [(0.0, -half), (radius, -half), (radius, half), (0.0, half)]
    return lathe(profile, seg=seg, material=material)


def cone(radius: float, height: float, seg: int = 16, material: str = "default") -> Mesh:
    half = height / 2.0
    profile: List[ProfilePoint] = [(0.0, -half), (radius, -half), (0.0, half)]
    return lathe(profile, seg=seg, material=material)


def box(sx: float, sy: float, sz: float, material: str = "default") -> Mesh:
    hx, hy, hz = sx / 2.0, sy / 2.0, sz / 2.0
    vertices: List[Vec3] = [
        (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz),
    ]
    faces: List[Tuple[int, ...]] = [
        (4, 5, 6, 7),  # +Z front
        (1, 0, 3, 2),  # -Z back
        (5, 1, 2, 6),  # +X
        (0, 4, 7, 3),  # -X
        (7, 6, 2, 3),  # +Y top
        (0, 1, 5, 4),  # -Y bottom
    ]
    return Mesh(vertices=vertices, faces=faces, material=material)


def build_primitive(kind: str, size: dict[str, Any], seg: int = 16, material: str = "default") -> Mesh:
    """Create a primitive from a part's ``primitive`` name and ``size`` dict."""
    kind = kind.lower()
    if kind == "ellipsoid":
        return ellipsoid(float(size.get("rx", 0.1)), float(size.get("ry", 0.1)),
                         float(size.get("rz", 0.1)), seg=seg, material=material)
    if kind == "sphere":
        return sphere(float(size.get("radius", 0.1)), seg=seg, material=material)
    if kind == "capsule":
        return capsule(float(size.get("radius", 0.05)), float(size.get("length", 0.2)),
                       seg=seg, material=material)
    if kind == "cylinder":
        return cylinder(float(size.get("radius", 0.05)), float(size.get("height", 0.2)),
                        seg=seg, material=material)
    if kind == "cone":
        return cone(float(size.get("radius", 0.05)), float(size.get("height", 0.2)),
                    seg=seg, material=material)
    if kind == "box":
        return box(float(size.get("sx", 0.1)), float(size.get("sy", 0.1)),
                   float(size.get("sz", 0.1)), material=material)
    raise ValueError(f"Unknown primitive: {kind}")
