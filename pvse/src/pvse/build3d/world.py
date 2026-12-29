"""Interactive walkthrough world generated from a finalized Building Studio plan.

The walkable world keeps every finished element of the plan (shell, structure,
finishes, services) and adds an interior layout derived from the structural grid:
partition walls with doorways, a staircase core between floors, room rectangles
and solid-wall colliders for first-person walking. Nothing here changes the plan
itself or its rendered video; it is built on demand for the walkthrough viewer.
"""

from __future__ import annotations

import math
from typing import Any

from pvse.build3d.models import BuildingBrief, ConstructionPlan, Grid
from pvse.build3d.planner import (
    MATERIALS,
    SLAB_THICKNESS_M,
    _custom_openings,
    _panel_openings,
    _point_in_poly,
    effective_materials,
)

WALK_EYE_HEIGHT_M = 1.62
WALK_RADIUS_M = 0.28
PARTITION_THICKNESS_M = 0.12
INTERIOR_DOOR_WIDTH_M = 0.90
INTERIOR_DOOR_HEIGHT_M = 2.05
STAIR_FRONT_LANDING_M = 0.90
STAIR_BACK_MARGIN_M = 0.55
STAIR_LANDING_DEPTH_M = 1.00
STAIR_RISE_TARGET_M = 0.185
STAIR_TREAD_MAX_M = 0.27

GROUND_KINDS = {"excavation", "pcc", "footing", "plinth_beam"}
WALKTHROUGH_COLORS = {
    "partition": "#e4dccb",
    "stair": "#8f7a63",
    "ground": "#6d7b66",
    "sky": "#bcd6ea",
}
TRANSPARENT_MATERIALS = {"glass": 0.38, "window": 0.38}


def walkthrough_colors(brief: BuildingBrief) -> dict[str, str]:
    palette = dict(MATERIALS)
    palette.update(effective_materials(brief))
    palette.update(WALKTHROUGH_COLORS)
    return palette


def _grid_axes(brief: BuildingBrief, grid: Grid) -> tuple[list[float], list[float]]:
    sx = grid.spacing_x_m
    sz = grid.spacing_z_m
    xs = [-brief.plot_width_m / 2 + i * sx for i in range(grid.columns_x)]
    zs = [-brief.plot_depth_m / 2 + j * sz for j in range(grid.columns_z)]
    return xs, zs


def _normalised_polygon(brief: BuildingBrief) -> list[tuple[float, float]]:
    raw = brief.plot_vertices_m or []
    xs_u = [p[0] for p in raw]
    ds_u = [p[1] for p in raw]
    cx0 = (min(xs_u) + max(xs_u)) / 2
    cd0 = (min(ds_u) + max(ds_u)) / 2
    return [(x - cx0, cd0 - d) for x, d in raw]


def _active_cells(
    brief: BuildingBrief, grid: Grid, xs: list[float], zs: list[float], sz: float, sx: float
) -> list[tuple[int, int]]:
    if brief.plot_shape == "custom" and brief.plot_vertices_m:
        poly = _normalised_polygon(brief)
        return [
            (i, j)
            for j in range(grid.bays_z)
            for i in range(grid.bays_x)
            if _point_in_poly(xs[i] + sx / 2, zs[j] + sz / 2, poly)
        ]
    return [(i, j) for j in range(grid.bays_z) for i in range(grid.bays_x)]


def _cut_segment(
    p0: tuple[float, float],
    p1: tuple[float, float],
    gaps: list[tuple[float, float]],
) -> list[tuple[float, float, float, float]]:
    dx, dz = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dz)
    if length < 1e-6:
        return []
    ux, uz = dx / length, dz / length
    blocked = sorted((max(0.0, c - w / 2), min(length, c + w / 2)) for c, w in gaps)
    spans: list[tuple[float, float]] = []
    cursor = 0.0
    for b0, b1 in blocked:
        if b0 - cursor > 0.02:
            spans.append((cursor, b0))
        cursor = max(cursor, b1)
    if length - cursor > 0.02:
        spans.append((cursor, length))
    return [
        (p0[0] + ux * a, p0[1] + uz * a, p0[0] + ux * b, p0[1] + uz * b)
        for a, b in spans
    ]


def _subtract_rect(
    rect: tuple[float, float, float, float], hole: tuple[float, float, float, float]
) -> list[tuple[float, float, float, float]]:
    x0, x1, z0, z1 = rect
    hx0, hx1, hz0, hz1 = hole
    ix0, ix1 = max(x0, hx0), min(x1, hx1)
    iz0, iz1 = max(z0, hz0), min(z1, hz1)
    if ix1 - ix0 <= 1e-3 or iz1 - iz0 <= 1e-3:
        return [rect]
    pieces: list[tuple[float, float, float, float]] = []
    if ix0 - x0 > 1e-3:
        pieces.append((x0, ix0, z0, z1))
    if x1 - ix1 > 1e-3:
        pieces.append((ix1, x1, z0, z1))
    if iz0 - z0 > 1e-3:
        pieces.append((ix0, ix1, z0, iz0))
    if z1 - iz1 > 1e-3:
        pieces.append((ix0, ix1, iz1, z1))
    return pieces


def _perimeter_edges(brief: BuildingBrief, grid: Grid) -> list[dict[str, Any]]:
    w, d = brief.plot_width_m, brief.plot_depth_m
    th = brief.wall_thickness
    if brief.plot_shape == "custom" and brief.plot_vertices_m:
        poly = _normalised_polygon(brief)
        centroid = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
        edges: list[dict[str, Any]] = []
        for index in range(len(poly)):
            p0 = poly[index]
            p1 = poly[(index + 1) % len(poly)]
            dx, dz = p1[0] - p0[0], p1[1] - p0[1]
            length = math.hypot(dx, dz)
            if length < 0.2:
                continue
            dirx, dirz = dx / length, dz / length
            nx, nz = dirz, -dirx
            mx, mz = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
            if (mx - centroid[0]) * nx + (mz - centroid[1]) * nz < 0:
                nx, nz = -nx, -nz
            n_panels = max(1, int(round(length / 4.0)))
            edges.append(
                {
                    "p0": p0,
                    "p1": p1,
                    "dir": (dirx, dirz),
                    "normal": (nx, nz),
                    "length": length,
                    "panels": n_panels,
                    "panel_len": length / n_panels,
                    "custom": True,
                    "edge": index,
                }
            )
        return edges
    edges = [
        {"p0": (-w / 2, d / 2 - th / 2), "p1": (w / 2, d / 2 - th / 2), "dir": (1.0, 0.0), "normal": (0.0, 1.0), "length": w, "side": "front", "panels": grid.bays_x, "panel_len": grid.spacing_x_m, "custom": False},
        {"p0": (-w / 2, -d / 2 + th / 2), "p1": (w / 2, -d / 2 + th / 2), "dir": (1.0, 0.0), "normal": (0.0, -1.0), "length": w, "side": "back", "panels": grid.bays_x, "panel_len": grid.spacing_x_m, "custom": False},
        {"p0": (-w / 2 + th / 2, -d / 2), "p1": (-w / 2 + th / 2, d / 2), "dir": (0.0, 1.0), "normal": (-1.0, 0.0), "length": d, "side": "left", "panels": grid.bays_z, "panel_len": grid.spacing_z_m, "custom": False},
        {"p0": (w / 2 - th / 2, -d / 2), "p1": (w / 2 - th / 2, d / 2), "dir": (0.0, 1.0), "normal": (1.0, 0.0), "length": d, "side": "right", "panels": grid.bays_z, "panel_len": grid.spacing_z_m, "custom": False},
    ]
    return edges


def _edge_openings(brief: BuildingBrief, edge: dict[str, Any], floor: int, panel: int) -> list[tuple[float, float, float, float]]:
    if edge["custom"]:
        return _custom_openings(brief, floor, edge["edge"], panel, edge["panel_len"])
    return _panel_openings(brief, floor, edge["side"], panel, edge["panel_len"])


def _entrance(brief: BuildingBrief, grid: Grid) -> dict[str, Any]:
    """First exterior door opening: centre on the wall line and the outward normal."""
    edges = _perimeter_edges(brief, grid)
    for edge in edges:
        for panel in range(edge["panels"]):
            for centre, ow, sill, _oh in _edge_openings(brief, edge, 0, panel):
                if sill <= 0.001:
                    u = (panel + 0.5) * edge["panel_len"] + centre
                    px = edge["p0"][0] + edge["dir"][0] * u
                    pz = edge["p0"][1] + edge["dir"][1] * u
                    return {"x": px, "z": pz, "width": ow, "normal": edge["normal"]}
    w, d = brief.plot_width_m, brief.plot_depth_m
    return {"x": -w / 2 + grid.spacing_x_m / 2, "z": d / 2, "width": 1.1, "normal": (0.0, 1.0)}


def _stair_cell(active: list[tuple[int, int]], entrance_cell: tuple[int, int]) -> tuple[int, int]:
    preferred = sorted(active, key=lambda c: (-c[0], c[1]))
    for cell in preferred:
        if cell != entrance_cell:
            return cell
    return preferred[0]


def _stair_geometry(
    cell: tuple[int, int], xs: list[float], zs: list[float], sx: float, sz: float, floor_height: float
) -> dict[str, Any]:
    i, j = cell
    x0, x1 = xs[i], xs[i] + sx
    z0, z1 = zs[j], zs[j] + sz
    steps = max(12, int(round(floor_height / STAIR_RISE_TARGET_M)))
    rise = floor_height / steps
    up_steps = (steps + 1) // 2
    down_steps = steps - up_steps
    width_each = max(0.35, min(1.0, (x1 - x0 - 2 * STAIR_BACK_MARGIN_M - 0.12) / 2.0))
    xa0 = x0 + STAIR_BACK_MARGIN_M
    xa1 = xa0 + width_each
    xb0 = xa1 + 0.12
    xb1 = min(x1 - STAIR_BACK_MARGIN_M, xb0 + width_each)
    z_top = z1 - STAIR_FRONT_LANDING_M
    available = z_top - z0 - STAIR_BACK_MARGIN_M - STAIR_LANDING_DEPTH_M
    tread = max(0.05, min(STAIR_TREAD_MAX_M, available / steps))
    z_b1 = z_top - down_steps * tread
    z_l0 = z_b1 - STAIR_LANDING_DEPTH_M
    z_l1 = z_b1
    z_bot = z_l0 + up_steps * tread
    mid_h = up_steps * rise
    boxes: list[dict[str, Any]] = []
    for k in range(1, up_steps + 1):
        top = k * rise
        boxes.append(
            {
                "position": [(xa0 + xa1) / 2, top / 2, z_bot - (k - 0.5) * tread],
                "size": [xa1 - xa0, top, tread],
            }
        )
    boxes.append(
        {
            "position": [(xa0 + xb1) / 2, mid_h / 2, (z_l0 + z_l1) / 2],
            "size": [xb1 - xa0, mid_h, z_l1 - z_l0],
        }
    )
    for k in range(1, down_steps + 1):
        top = (up_steps + k) * rise
        boxes.append(
            {
                "position": [(xb0 + xb1) / 2, top / 2, z_b1 + (k - 0.5) * tread],
                "size": [xb1 - xb0, top, tread],
            }
        )
    opening = (min(xa0, xb0) - 0.03, xb1 + 0.03, z_l0 - 0.03, z_top + 0.03)
    landing_x = (xa0 + xb1) / 2
    landing_z = z_top + STAIR_FRONT_LANDING_M / 2
    return {
        "boxes": boxes,
        "opening": opening,
        "landing": (landing_x, landing_z),
        "cell_bounds": (x0, x1, z0, z1),
        "steps": steps,
        "tread": tread,
    }


def _axis_name(index: int, count: int, names: tuple[str, ...], prefix: str, single: str) -> str:
    if count <= 1:
        return single
    if index == 0:
        return names[0]
    if index == count - 1:
        return names[-1]
    if count == len(names):
        return names[index]
    return f"{prefix} {index + 1}"


def _room_name(i: int, j: int, bays_x: int, bays_z: int) -> str:
    col = _axis_name(i, bays_x, ("left", "centre", "right"), "col", "centre")
    row = _axis_name(j, bays_z, ("back", "middle", "front"), "row", "")
    parts = [p for p in (row, col) if p]
    return "-".join(parts) + " room" if parts else "room"


def build_walkthrough(plan: ConstructionPlan) -> dict[str, Any]:
    """Build the first-person walkthrough description for a finalized plan."""
    brief = plan.brief
    grid = plan.grid
    floors = brief.floors
    height = brief.floor_height_m
    sx, sz = grid.spacing_x_m, grid.spacing_z_m
    xs, zs = _grid_axes(brief, grid)
    active = _active_cells(brief, grid, xs, zs, sz, sx)
    active_set = set(active)
    entrance = _entrance(brief, grid)
    ent_cell = None
    for i, j in active:
        if xs[i] <= entrance["x"] <= xs[i] + sx and zs[j] <= entrance["z"] <= zs[j] + sz:
            ent_cell = (i, j)
            break
    if ent_cell is None:
        ent_cell = active[0]
    stair_cell = _stair_cell(active, ent_cell) if floors > 1 else None

    colors = walkthrough_colors(brief)
    materials = {
        name: {"color": color, "opacity": TRANSPARENT_MATERIALS.get(name, 1.0)}
        for name, color in colors.items()
    }

    floor_levels = [round(f * height + 0.04, 4) for f in range(floors)]
    elements: list[dict[str, Any]] = []

    def push(kind: str, material: str, position: Any, size: Any, rotation: float = 0.0) -> None:
        elements.append(
            {
                "kind": kind,
                "material": material,
                "position": [round(float(v), 4) for v in position],
                "size": [round(float(v), 4) for v in size],
                "rotation": round(float(rotation), 2),
            }
        )

    # Final shell and structure, with the floor finish sitting flush on each slab.
    for element in plan.elements:
        if element.kind in GROUND_KINDS:
            continue
        pos = list(element.position)
        size = list(element.size)
        if element.kind == "floor_finish" and element.floor is not None:
            pos[1] = element.floor * height + size[1] / 2.0
        elements.append(
            {
                "kind": element.kind,
                "material": element.material,
                "position": [round(float(v), 4) for v in pos],
                "size": [round(float(v), 4) for v in size],
                "rotation": round(float(element.rotation_y), 2),
                "floor": element.floor,
            }
        )

    colliders: list[dict[str, Any]] = []
    rooms: list[dict[str, Any]] = []
    stair_info: dict[str, Any] | None = None

    # Interior layout: partition walls with one doorway per shared cell edge.
    partition_bottom = 0.15
    partition_top = height - SLAB_THICKNESS_M
    partition_height = max(0.4, partition_top - partition_bottom)
    door_h = min(INTERIOR_DOOR_HEIGHT_M, max(0.4, partition_height - 0.12))
    lintel_h = max(0.0, partition_height - door_h)

    for floor in range(floors):
        base = floor * height
        room_boxes: list[tuple[int, int]] = []
        for j in range(grid.bays_z):
            for i in range(grid.bays_x):
                if (i, j) not in active_set:
                    continue
                room_boxes.append((i, j))
                is_stair = stair_cell == (i, j)
                room_name = "Stair hall" if is_stair else _room_name(i, j, grid.bays_x, grid.bays_z)
                rooms.append(
                    {
                        "id": f"f{floor}-r{i}-{j}",
                        "floor": floor,
                        "name": room_name,
                        "label": f"Floor {floor + 1} · {room_name}",
                        "x0": round(xs[i], 4),
                        "x1": round(xs[i] + sx, 4),
                        "z0": round(zs[j], 4),
                        "z1": round(zs[j] + sz, 4),
                        "cx": round(xs[i] + sx / 2, 4),
                        "cz": round(zs[j] + sz / 2, 4),
                        "area": round(sx * sz, 2),
                        "stair": is_stair,
                    }
                )
        # Vertical partitions (shared edge between cell (i,j) and (i+1,j)).
        for i, j in active:
            if (i + 1, j) not in active_set:
                continue
            xl = xs[i] + sx
            z0, z1 = zs[j], zs[j] + sz
            mid = (z0 + z1) / 2.0
            gap = INTERIOR_DOOR_WIDTH_M / 2.0
            for za, zb in ((z0, mid - gap), (mid + gap, z1)):
                if zb - za > 0.02:
                    push(
                        "partition",
                        "partition",
                        (xl, base + partition_bottom + partition_height / 2.0, (za + zb) / 2.0),
                        (PARTITION_THICKNESS_M, partition_height, zb - za),
                    )
                    colliders.append(
                        {
                            "x1": round(xl, 4),
                            "z1": round(za, 4),
                            "x2": round(xl, 4),
                            "z2": round(zb, 4),
                            "floor": floor,
                            "thickness": PARTITION_THICKNESS_M,
                        }
                    )
            if lintel_h > 1e-3:
                push(
                    "partition",
                    "partition",
                    (xl, base + partition_bottom + door_h + lintel_h / 2.0, mid),
                    (PARTITION_THICKNESS_M, lintel_h, INTERIOR_DOOR_WIDTH_M),
                )
        # Horizontal partitions (shared edge between cell (i,j) and (i,j+1)).
        for i, j in active:
            if (i, j + 1) not in active_set:
                continue
            zl = zs[j] + sz
            x0, x1 = xs[i], xs[i] + sx
            mid = (x0 + x1) / 2.0
            gap = INTERIOR_DOOR_WIDTH_M / 2.0
            for xa, xb in ((x0, mid - gap), (mid + gap, x1)):
                if xb - xa > 0.02:
                    push(
                        "partition",
                        "partition",
                        ((xa + xb) / 2.0, base + partition_bottom + partition_height / 2.0, zl),
                        (xb - xa, partition_height, PARTITION_THICKNESS_M),
                    )
                    colliders.append(
                        {
                            "x1": round(xa, 4),
                            "z1": round(zl, 4),
                            "x2": round(xb, 4),
                            "z2": round(zl, 4),
                            "floor": floor,
                            "thickness": PARTITION_THICKNESS_M,
                        }
                    )
            if lintel_h > 1e-3:
                push(
                    "partition",
                    "partition",
                    (mid, base + partition_bottom + door_h + lintel_h / 2.0, zl),
                    (INTERIOR_DOOR_WIDTH_M, lintel_h, PARTITION_THICKNESS_M),
                )

    # Perimeter wall colliders (doors on floor 0 are gaps; windows stay solid).
    for floor in range(floors):
        for edge in _perimeter_edges(brief, grid):
            gaps: list[tuple[float, float]] = []
            if floor == 0:
                for panel in range(edge["panels"]):
                    for centre, ow, sill, _oh in _edge_openings(brief, edge, 0, panel):
                        if sill <= 0.001:
                            gaps.append(((panel + 0.5) * edge["panel_len"] + centre, ow))
            for x1, z1, x2, z2 in _cut_segment(edge["p0"], edge["p1"], gaps):
                colliders.append(
                    {
                        "x1": round(x1, 4),
                        "z1": round(z1, 4),
                        "x2": round(x2, 4),
                        "z2": round(z2, 4),
                        "floor": floor,
                        "thickness": round(brief.wall_thickness, 4),
                    }
                )

    # Staircase core, stairwell openings in slabs/finishes and safety colliders.
    if stair_cell is not None:
        geom = _stair_geometry(stair_cell, xs, zs, sx, sz, height)
        opening = geom["opening"]
        ox0, ox1, oz0, oz1 = opening
        for floor in range(floors - 1):
            base = floor * height
            for box in geom["boxes"]:
                p = box["position"]
                push("stair", "stair", (p[0], base + p[1], p[2]), box["size"])
        for floor in range(floors):
            for x1, z1, x2, z2 in (
                (ox0, oz0, ox1, oz0),
                (ox1, oz0, ox1, oz1),
                (ox1, oz1, ox0, oz1),
                (ox0, oz1, ox0, oz0),
            ):
                colliders.append(
                    {"x1": round(x1, 4), "z1": round(z1, 4), "x2": round(x2, 4), "z2": round(z2, 4), "floor": floor, "thickness": 0.05}
                )
        # Cut stairwell holes through the slabs and the floor finishes above them.
        cut_kinds = ("slab", "floor_finish")
        rebuilt: list[dict[str, Any]] = []
        for item in elements:
            if item["kind"] not in cut_kinds or item.get("floor") is None:
                rebuilt.append(item)
                continue
            ef = item["floor"]
            if item["kind"] == "slab":
                pierces = ef < floors - 1
            else:
                pierces = 1 <= ef <= floors - 1
            if not pierces:
                rebuilt.append(item)
                continue
            px, py, pz = item["position"]
            ex, ey, ez = item["size"]
            if abs(item.get("rotation", 0.0)) > 1e-6:
                rebuilt.append(item)
                continue
            pieces = _subtract_rect((px - ex / 2, px + ex / 2, pz - ez / 2, pz + ez / 2), opening)
            for x0, x1, z0, z1 in pieces:
                piece = dict(item)
                piece["position"] = [round((x0 + x1) / 2, 4), py, round((z0 + z1) / 2, 4)]
                piece["size"] = [round(x1 - x0, 4), ey, round(z1 - z0, 4)]
                rebuilt.append(piece)
        elements = rebuilt
        landing = geom["landing"]
        stair_room_ids = [r["id"] for r in rooms if r["stair"]]
        stair_info = {
            "cell": {"x0": round(geom["cell_bounds"][0], 4), "x1": round(geom["cell_bounds"][1], 4), "z0": round(geom["cell_bounds"][2], 4), "z1": round(geom["cell_bounds"][3], 4)},
            "landing": {"x": round(landing[0], 4), "z": round(landing[1], 4)},
            "room_ids": stair_room_ids,
            "floors": floors - 1,
        }

    spawn = {
        "x": round(entrance["x"] + entrance["normal"][0] * 3.5, 4),
        "z": round(entrance["z"] + entrance["normal"][1] * 3.5, 4),
        "yaw": round(math.atan2(entrance["normal"][0], entrance["normal"][1]), 4),
        "floor": 0,
    }
    return {
        "version": 1,
        "title": plan.title,
        "units": "metres",
        "floors": floors,
        "floor_height": height,
        "floor_levels": floor_levels,
        "eye_height": WALK_EYE_HEIGHT_M,
        "player_radius": WALK_RADIUS_M,
        "footprint": {"width": brief.plot_width_m, "depth": brief.plot_depth_m, "height": plan.total_height_m},
        "background": WALKTHROUGH_COLORS["sky"],
        "ground_color": WALKTHROUGH_COLORS["ground"],
        "materials": materials,
        "elements": elements,
        "rooms": rooms,
        "colliders": colliders,
        "stairs": stair_info,
        "spawn": spawn,
    }
