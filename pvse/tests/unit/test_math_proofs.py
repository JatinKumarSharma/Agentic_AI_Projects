"""Mathematical proofs for PVSE's pure computation elements.

Each test states one theorem and proves it either over a finite domain
(exhaustive enumeration) or with a deterministic seeded sweep and an explicit
numeric tolerance. Nothing here depends on an LLM, the network or Chrome.
"""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from pvse.colony import checks
from pvse.gpu import config as gpu_config
from pvse.production import vector_line
from pvse.production.vector_line import (
    FPS,
    MAX_DURATION_SECONDS,
    MAX_SCENES,
    MIN_SCENE_FRAMES,
    RENDER_SEGMENT_SECONDS,
    VectorBrief,
    _fallback_beats,
    _render_segmented,
    _sample_indices,
    _segment_frames,
    scene_count_for,
    split_frames,
)
from pvse.scene3d.camera import CameraTrack, orbit_camera
from pvse.scene3d.timeline import Timeline
from pvse.studio3d import raster
from pvse.studio3d.camera import Camera
from pvse.studio3d.math3d import (
    compose,
    inverse,
    look_at,
    mat_mul,
    matrix_equals,
    perspective,
    rotate_x,
    rotate_y,
    rotate_z,
    transform4,
    transform_dir,
    transform_point,
    translate,
    v_add,
    v_cross,
    v_dot,
    v_len,
    v_norm,
    v_sub,
)
from pvse.studio3d.material import Material

EPS = 1e-6
ID4 = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)


def _rng(seed: int = 20261227) -> random.Random:
    return random.Random(seed)


def _vec(rng: random.Random, lo: float = -5.0, hi: float = 5.0):
    return (rng.uniform(lo, hi), rng.uniform(lo, hi), rng.uniform(lo, hi))


def _affine(rng: random.Random):
    pos = _vec(rng)
    rot = (rng.uniform(-180, 180), rng.uniform(-180, 180), rng.uniform(-180, 180))
    scl = tuple(rng.choice((1, -1)) * rng.uniform(0.3, 3.0) for _ in range(3))
    return compose(pos, rot, scl), pos, rot, scl


def _transpose3(m):
    return (
        m[0], m[4], m[8], m[3],
        m[1], m[5], m[9], m[7],
        m[2], m[6], m[10], m[11],
        m[12], m[13], m[14], m[15],
    )


# -- 1. vector and matrix algebra (studio3d/math3d.py) ---------------------


def test_cross_product_is_anticommutative_bilinear_and_satisfies_lagrange():
    rng = _rng(1)
    for _ in range(300):
        a, b, c = _vec(rng), _vec(rng), _vec(rng)
        lam = rng.uniform(-3.0, 3.0)
        ab = v_cross(a, b)
        assert v_dot(ab, a) == pytest.approx(0.0, abs=1e-9)
        assert v_dot(ab, b) == pytest.approx(0.0, abs=1e-9)
        for i in range(3):
            assert ab[i] == pytest.approx(-v_cross(b, a)[i], abs=1e-9)
        lhs = v_cross(v_add(tuple(lam * x for x in a), b), c)
        rhs = v_add(tuple(lam * x for x in v_cross(a, c)), v_cross(b, c))
        for i in range(3):
            assert lhs[i] == pytest.approx(rhs[i], abs=1e-9)
        # Lagrange's identity: |a x b|^2 = |a|^2 |b|^2 - (a.b)^2
        assert v_len(ab) ** 2 == pytest.approx(
            v_len(a) ** 2 * v_len(b) ** 2 - v_dot(a, b) ** 2, rel=1e-9, abs=1e-12
        )


def test_v_norm_is_idempotent_and_maps_zero_to_zero():
    rng = _rng(2)
    assert v_norm((0.0, 0.0, 0.0)) == (0.0, 0.0, 0.0)
    for _ in range(200):
        v = _vec(rng)
        n = v_norm(v)
        assert v_len(n) == pytest.approx(1.0, abs=1e-12)
        n2 = v_norm(n)
        for i in range(3):
            assert n2[i] == pytest.approx(n[i], abs=1e-12)
        # Direction is preserved: n = v / |v|
        for i in range(3):
            assert n[i] == pytest.approx(v[i] / v_len(v), abs=1e-12)


@pytest.mark.parametrize("maker", [rotate_x, rotate_y, rotate_z])
def test_rotations_are_orthogonal_with_determinant_one(maker):
    for step in range(48):  # every 7.5 degrees over a full turn
        deg = step * 7.5
        r = maker(deg)
        prod = mat_mul(_transpose3(r), r)
        assert matrix_equals(prod, ID4, 1e-9), deg
        det = (
            r[0] * (r[5] * r[10] - r[6] * r[9])
            - r[1] * (r[4] * r[10] - r[6] * r[8])
            + r[2] * (r[4] * r[9] - r[5] * r[8])
        )
        assert det == pytest.approx(1.0, abs=1e-9)
        # A rotation keeps lengths and the origin fixed.
        v = (0.3, -1.2, 2.4)
        tv = transform_point(r, v)
        assert v_len(tv) == pytest.approx(v_len(v), abs=1e-9)
        assert transform_point(r, (0.0, 0.0, 0.0)) == pytest.approx((0.0, 0.0, 0.0), abs=1e-9)


def test_compose_applies_scale_then_rotation_then_translation():
    rng = _rng(3)
    for _ in range(200):
        m, pos, rot, scl = _affine(rng)
        v = _vec(rng)
        scaled = (v[0] * scl[0], v[1] * scl[1], v[2] * scl[2])
        r = mat_mul(rotate_z(rot[2]), mat_mul(rotate_y(rot[1]), rotate_x(rot[0])))
        rotated = transform_dir(r, scaled)
        expected = v_add(pos, rotated)
        got = transform_point(m, v)
        for i in range(3):
            assert got[i] == pytest.approx(expected[i], abs=1e-9)
        # A direction has no translation: transform_dir ignores the offset.
        d = transform_dir(m, v)
        d_got = transform_dir(translate(pos[0], pos[1], pos[2]), d)
        for i in range(3):
            assert d_got[i] == pytest.approx(d[i], abs=1e-9)


def test_matrix_inverse_is_two_sided_and_singular_raises():
    rng = _rng(4)
    for _ in range(200):
        m, _, _, _ = _affine(rng)
        inv = inverse(m)
        assert matrix_equals(mat_mul(m, inv), ID4, 1e-7)
        assert matrix_equals(mat_mul(inv, m), ID4, 1e-7)
        v = _vec(rng)
        back = transform_point(inv, transform_point(m, v))
        assert back == pytest.approx(v, abs=1e-7)
    with pytest.raises(ValueError):
        inverse((0.0,) * 16)


def test_matrix_multiplication_is_associative_and_order_consistent():
    rng = _rng(5)
    for _ in range(100):
        a, _, _, _ = _affine(rng)
        b, _, _, _ = _affine(rng)
        c, _, _, _ = _affine(rng)
        assert matrix_equals(mat_mul(mat_mul(a, b), c), mat_mul(a, mat_mul(b, c)), 1e-7)
        v = _vec(rng)
        left = transform_point(mat_mul(a, b), v)  # (AB)v = A(Bv)
        right = transform_point(a, transform_point(b, v))
        assert left == pytest.approx(right, abs=1e-7)


def test_look_at_is_a_rigid_motion_placing_eye_at_origin_and_target_on_negative_z():
    rng = _rng(6)
    for _ in range(200):
        eye, target = _vec(rng), _vec(rng)
        if v_len(v_sub(target, eye)) < 0.5:
            continue
        # skip near-degenerate up vectors
        fwd = v_norm(v_sub(target, eye))
        if abs(fwd[1]) > 0.99:
            continue
        view = look_at(eye, target)
        # the rotation block of the view matrix is orthogonal with determinant +1
        rot3 = (
            view[0], view[1], view[2], 0.0,
            view[4], view[5], view[6], 0.0,
            view[8], view[9], view[10], 0.0,
            0.0, 0.0, 0.0, 1.0,
        )
        assert matrix_equals(mat_mul(_transpose3(rot3), rot3), ID4, 1e-8)
        det = (
            view[0] * (view[5] * view[10] - view[6] * view[9])
            - view[1] * (view[4] * view[10] - view[6] * view[8])
            + view[2] * (view[4] * view[9] - view[5] * view[8])
        )
        assert det == pytest.approx(1.0, abs=1e-8)
        assert transform_point(view, eye) == pytest.approx((0.0, 0.0, 0.0), abs=1e-8)
        dist = v_len(v_sub(target, eye))
        t_view = transform_point(view, target)
        assert t_view == pytest.approx((0.0, 0.0, -dist), abs=1e-8)


def test_perspective_maps_near_and_far_to_minus_one_and_one_monotonically():
    for fov in (20.0, 40.0, 90.0):
        for aspect in (0.5, 1.0, 16.0 / 9.0, 2.0):
            for near, far in ((0.05, 50.0), (0.2, 200.0)):
                p = perspective(fov, aspect, near, far)
                samples = []
                for k in range(1, 100):
                    z = -(near + (far - near) * k / 100.0)
                    cz, cw = transform4(p, (0.0, 0.0, z))[2], transform4(p, (0.0, 0.0, z))[3]
                    samples.append((z, cz / cw))
                # near plane -> -1, far plane -> +1
                z_near, c_near = transform4(p, (0.0, 0.0, -near))[2], transform4(p, (0.0, 0.0, -near))[3]
                z_far, c_far = transform4(p, (0.0, 0.0, -far))[2], transform4(p, (0.0, 0.0, -far))[3]
                assert z_near / c_near == pytest.approx(-1.0, abs=1e-9)
                assert z_far / c_far == pytest.approx(1.0, abs=1e-9)
                # samples run from the near plane (k=1, z closest to 0) to the far plane
                # (k=99, most negative z): z strictly decreases and NDC z strictly increases
                for (za, na), (zb, nb) in zip(samples, samples[1:]):
                    assert za > zb and nb > na
                    assert -1.0 < na < 1.0
                # horizontal scale is f/aspect and perspective divide by -z
                f = 1.0 / math.tan(math.radians(fov) / 2.0)
                x = 1.3
                z = -2.0
                clip = transform4(p, (x, 0.0, z))
                assert clip[0] / clip[3] == pytest.approx((f / aspect) * x / (-z), abs=1e-12)


# -- 2. timeline and camera track -----------------------------------------


def test_timeline_seconds_and_frame_at_are_inverse_on_integer_frames():
    for fps in (24, 25, 30, 60):
        tl = Timeline(fps=fps, duration_frames=fps * 10)
        assert tl.duration_seconds == pytest.approx(10.0)
        for frame in range(0, tl.duration_frames + 1):
            assert tl.frame_at(tl.seconds(frame)) == frame
        assert tl.frame_at(-5.0) == 0
        assert tl.frame_at(1e9) == tl.duration_frames
        assert tl.frame_at(tl.duration_seconds) == tl.duration_frames


def test_orbit_camera_stays_on_a_circle_around_the_target():
    rng = _rng(7)
    for _ in range(60):
        target = _vec(rng, -10.0, 10.0)
        radius = rng.uniform(0.5, 20.0)
        height = rng.uniform(-5.0, 5.0)
        for deg in range(0, 360, 15):
            cam = orbit_camera(target, radius, deg, height)
            px, py, pz = cam.position
            horizontal = math.hypot(px - target[0], pz - target[2])
            assert horizontal == pytest.approx(radius, abs=1e-9)
            assert py == pytest.approx(target[1] + height, abs=1e-12)
            view = cam.view_matrix()
            dist = math.sqrt(radius * radius + height * height)
            assert transform_point(view, cam.position) == pytest.approx((0.0, 0.0, 0.0), abs=1e-8)
            assert transform_point(view, target) == pytest.approx((0.0, 0.0, -dist), abs=1e-8)


def test_camera_track_is_piecewise_linear_and_clamped_outside_keyframes():
    rng = _rng(8)
    track = CameraTrack()
    frames = [0, 12, 30, 47, 90]
    cams = [Camera(position=_vec(rng, -2, 2), target=_vec(rng, -1, 1), fov_deg=30.0 + i * 5.0) for i in range(len(frames))]
    for f, c in zip(reversed(frames), reversed(cams)):  # inserted out of order; add sorts
        track.add(f, c)
    assert track.frames() == sorted(frames)
    for f, c in zip(frames, cams):
        s = track.sample(f)
        assert s.position == pytest.approx(c.position, abs=1e-12)
        assert s.target == pytest.approx(c.target, abs=1e-12)
        assert s.fov_deg == pytest.approx(c.fov_deg, abs=1e-12)
    for (f0, c0), (f1, c1) in zip(zip(frames, cams), list(zip(frames, cams))[1:]):
        for k in range(1, 10):
            t = k / 10.0
            s = track.sample(f0 + (f1 - f0) * t)
            for i in range(3):
                assert s.position[i] == pytest.approx(c0.position[i] + (c1.position[i] - c0.position[i]) * t, abs=1e-9)
                assert s.target[i] == pytest.approx(c0.target[i] + (c1.target[i] - c0.target[i]) * t, abs=1e-9)
            assert s.fov_deg == pytest.approx(c0.fov_deg + (c1.fov_deg - c0.fov_deg) * t, abs=1e-9)
    assert track.sample(-10).position == pytest.approx(cams[0].position)
    assert track.sample(999).position == pytest.approx(cams[-1].position)
    assert CameraTrack().sample(0).position == Camera().position


# -- 3. rasterizer geometry ------------------------------------------------


def test_hull2d_is_strictly_convex_ccw_and_contains_every_input_point():
    rng = _rng(9)
    cases = [([], []), ([(0.0, 0.0)], []), ([(1.0, 1.0), (1.0, 1.0)], [])]
    cases.append(([(0.0, 0.0), (1.0, 1.0), (2.0, 2.0)], [(0.0, 0.0), (2.0, 2.0)]))  # collinear -> segment ends
    for _ in range(300):
        pts = [(round(rng.uniform(-10, 10), 4), round(rng.uniform(-10, 10), 4)) for _ in range(rng.randint(3, 30))]
        cases.append((pts, None))
    for pts, expected in cases:
        hull = raster._hull2d(pts)
        if expected is not None:
            assert hull == expected
            continue
        unique = sorted(set(pts))
        if len(hull) < 3:
            # only possible when every point is collinear: the hull degenerates to a segment
            assert all(
                (p[0] - unique[0][0]) * (q[1] - unique[0][1]) - (p[1] - unique[0][1]) * (q[0] - unique[0][0]) == 0
                for p in unique for q in unique
            )
            continue
        assert len(set(hull)) == len(hull)
        assert set(hull) <= set(unique)
        n = len(hull)
        for i in range(n):
            o, a, b = hull[i], hull[(i + 1) % n], hull[(i + 2) % n]
            turn = (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
            assert turn > 0.0, "hull must be strictly convex and counter-clockwise"
        # every input point lies inside or on every CCW edge
        for p in unique:
            for i in range(n):
                a, b = hull[i], hull[(i + 1) % n]
                cross = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
                assert cross >= -1e-9


def test_clip_near_cuts_the_polygon_exactly_on_the_plane():
    rng = _rng(10)
    # all in -> unchanged
    poly = [(tuple(rng.uniform(-1, 1) for _ in range(3)), (rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1), 0.5)) for _ in range(4)]
    assert raster._clip_near(poly, 0.25) == poly
    # all out -> empty
    poly_out = [(v, (c[0], c[1], c[2], 0.1)) for v, c in poly]
    assert raster._clip_near(poly_out, 0.25) == []
    for _ in range(200):
        n = rng.randint(3, 7)
        poly = [
            (_vec(rng), (rng.uniform(-2, 2), rng.uniform(-2, 2), rng.uniform(-2, 2), rng.uniform(-0.5, 1.5)))
            for _ in range(n)
        ]
        near = rng.choice((0.05, 0.25, 0.5))
        out = raster._clip_near(poly, near)
        # every retained vertex is in front of or on the near plane
        for _, c in out:
            assert c[3] >= near - 1e-12
        # a vertex produced by clipping has w == near exactly
        orig_ids = {id(c) for _, c in poly}
        for _, c in out:
            if id(c) not in orig_ids:
                assert c[3] == pytest.approx(near, abs=1e-12)
        # clean exit: the one vertex crossing the plane creates one clipped vertex + one retained
        assert len(out) <= 2 * n
        # input vertices strictly inside must appear in the output
        inside = [c for _, c in poly if c[3] >= near]
        for c in inside:
            assert any(o[3] == c[3] and o[0] == c[0] for _, o in out)


def _weights(ax, ay, bx, by, cx, cy, px, py):
    signed = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    sgn = 1.0 if signed > 0 else -1.0
    area = abs(signed)
    e0x, e0y = -(cy - by) * sgn, (cx - bx) * sgn
    e1x, e1y = -(ay - cy) * sgn, (ax - cx) * sgn
    w0 = (px - bx) * e0x + (py - by) * e0y
    w1 = (px - cx) * e1x + (py - cy) * e1y
    return w0, w1, area


def test_fill_triangle_covers_exactly_the_pixels_whose_centre_lies_inside():
    rng = _rng(11)
    width, height = 48, 36
    checked_inside = checked_outside = 0
    for trial in range(250):
        ax, ay = rng.uniform(-6, width + 6), rng.uniform(-6, height + 6)
        bx, by = rng.uniform(-6, width + 6), rng.uniform(-6, height + 6)
        cx, cy = rng.uniform(-6, width + 6), rng.uniform(-6, height + 6)
        if abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) < 1e-3:
            continue
        buf = bytearray(width * height * 3)
        zbuf = [0.0] * (width * height)
        raster._fill_triangle(
            buf, zbuf, width, height,
            ax, ay, 0.5, bx, by, 0.5, cx, cy, 0.5,
            (10, 20, 30), 1.0,
        )
        for py in range(height):
            for px in range(width):
                w0, w1, area = _weights(ax, ay, bx, by, cx, cy, px + 0.5, py + 0.5)
                w2 = area - w0 - w1
                filled = zbuf[py * width + px] != 0.0  # 1/w interpolation of 0.5 is 0.5 up to rounding
                if min(w0, w1, w2) > 1e-7:
                    checked_inside += 1
                    assert filled, (trial, px, py, w0, w1, w2)
                    assert buf[(py * width + px) * 3 : (py * width + px) * 3 + 3] == bytes((10, 20, 30))
                elif min(w0, w1, w2) < -1e-7:
                    checked_outside += 1
                    assert not filled, (trial, px, py, w0, w1, w2)
    assert checked_inside > 1000 and checked_outside > 1000


def test_barycentric_weights_are_a_partition_of_unity_and_reproduce_vertices():
    rng = _rng(12)
    for _ in range(300):
        a = (rng.uniform(0, 10), rng.uniform(0, 10))
        b = (rng.uniform(0, 10), rng.uniform(0, 10))
        c = (rng.uniform(0, 10), rng.uniform(0, 10))
        area = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
        if area < 1e-3:
            continue
        # w0 is the barycentric weight of a, w1 that of b, and (ar - w0 - w1) that of c
        w0, w1, ar = _weights(*a, *b, *c, *a)
        assert w0 == pytest.approx(ar, abs=1e-9) and abs(w1) < 1e-9
        w0, w1, ar = _weights(*a, *b, *c, *b)
        assert abs(w0) < 1e-9 and w1 == pytest.approx(ar, abs=1e-9)
        w0, w1, ar = _weights(*a, *b, *c, *c)
        assert abs(w0) < 1e-9 and abs(w1) < 1e-9
        # affine reproduction: p = la*a + lb*b + lc*c
        la, lb = rng.random(), rng.random()
        lc = rng.random()
        s = la + lb + lc
        la, lb, lc = la / s, lb / s, lc / s
        p = (la * a[0] + lb * b[0] + lc * c[0], la * a[1] + lb * b[1] + lc * c[1])
        w0, w1, ar = _weights(*a, *b, *c, *p)
        assert w0 / ar == pytest.approx(la, abs=1e-9)
        assert w1 / ar == pytest.approx(lb, abs=1e-9)
        assert (ar - w0 - w1) / ar == pytest.approx(lc, abs=1e-9)


def test_fill_triangle_writes_the_linear_inverse_depth_at_each_pixel_and_blends_alpha():
    width, height = 40, 30
    ax, ay, bx, by, cx, cy = 2.3, 1.7, 37.2, 6.1, 17.4, 28.3
    inv_a, inv_b, inv_c = 0.25, 0.5, 1.0
    buf = bytearray(width * height * 3)
    zbuf = [0.0] * (width * height)
    raster._fill_triangle(buf, zbuf, width, height, ax, ay, inv_a, bx, by, inv_b, cx, cy, inv_c, (200, 100, 50), 1.0)
    seen = 0
    for py in range(height):
        for px in range(width):
            w0, w1, area = _weights(ax, ay, bx, by, cx, cy, px + 0.5, py + 0.5)
            w2 = area - w0 - w1
            if min(w0, w1, w2) > 1e-7:
                want = (w0 * inv_a + w1 * inv_b + w2 * inv_c) / area
                assert zbuf[py * width + px] == pytest.approx(want, abs=1e-9)
                seen += 1
    assert seen > 200
    # alpha blending with a known background: out = int(old * (1-a) + c * a + 0.5)
    buf2 = bytearray([100] * (width * height * 3))
    zbuf2 = [0.0] * (width * height)
    raster._fill_triangle(buf2, zbuf2, width, height, ax, ay, 0.5, bx, by, 0.5, cx, cy, 0.5, (200, 100, 50), 0.35)
    o = (20 * width + 15) * 3
    raster._fill_triangle(
        bytearray(width * height * 3), [0.0] * (width * height), width, height,
        ax, ay, 0.5, bx, by, 0.5, cx, cy, 0.5, (200, 100, 50), 1.0,
    )
    # a pixel in the interior blends, one outside does not
    w0, w1, area = _weights(ax, ay, bx, by, cx, cy, 15.5, 20.5)
    if min(w0, w1, area - w0 - w1) > 1e-7:
        assert buf2[o] == int(100 * 0.65 + 200 * 0.35 + 0.5)
        assert buf2[o + 1] == int(100 * 0.65 + 100 * 0.35 + 0.5)
        assert buf2[o + 2] == int(100 * 0.65 + 50 * 0.35 + 0.5)
    # outside pixel untouched
    assert buf2[0:3] == bytes((100, 100, 100))
    # degenerate (collinear) triangle writes nothing
    buf3 = bytearray(width * height * 3)
    zbuf3 = [0.0] * (width * height)
    raster._fill_triangle(buf3, zbuf3, width, height, 1, 1, 0.5, 2, 2, 0.5, 3, 3, 0.5, (1, 2, 3), 1.0)
    assert buf3 == bytearray(width * height * 3) and all(z == 0.0 for z in zbuf3)


def test_with_ground_tiles_cover_the_square_exactly_and_project_shadows_along_the_light():
    ground_y = -0.5
    half = 6.0
    cells = 4
    light = (0.4, 0.8, 0.0)
    # top face of a cube with an upward normal: n = (0, 4, 0), n.light > 0
    verts = [
        (1.0, 2.0, -1.0), (1.0, 2.0, 1.0), (3.0, 2.0, 1.0), (3.0, 2.0, -1.0),
        (1.0, ground_y, -1.0), (1.0, ground_y, 1.0), (3.0, ground_y, 1.0), (3.0, ground_y, -1.0),
    ]
    top = (0, 1, 2, 3)
    out_v, out_f, out_m, out_mat = raster.with_ground(
        verts, [top], ["body"], {"body": Material(name="body", color="#888888")},
        ground_y=ground_y, half_extent=half, cells=cells, light_dir=light, shadows=True,
    )
    cols = cells + 1
    base = len(verts)
    ground_vertices = out_v[base : base + cols * cols]
    assert len(ground_vertices) == cols * cols
    assert all(v[1] == ground_y for v in ground_vertices)
    xs = sorted({v[0] for v in ground_vertices})
    zs = sorted({v[2] for v in ground_vertices})
    assert xs[0] == -half and xs[-1] == half and zs[0] == -half and zs[-1] == half
    assert len(xs) == cols and len(zs) == cols
    ground_faces = [f for f, m in zip(out_f, out_m) if m == raster.GROUND_MATERIAL]
    assert len(ground_faces) == 2 * cells * cells
    step = 2.0 * half / cells
    area_sum = 0.0
    for face in ground_faces:
        p0, p1, p2 = (out_v[i] for i in face)
        area_sum += abs((p1[0] - p0[0]) * (p2[2] - p0[2]) - (p1[2] - p0[2]) * (p2[0] - p0[0])) / 2.0
    assert area_sum == pytest.approx((2.0 * half) ** 2, abs=1e-9)
    # each cell is a step x step square split into two triangles, so cells^2 * step^2 = (2*half)^2
    assert step * step * cells * cells == pytest.approx(area_sum)
    # shadow projection is exact along the normalised light direction
    l_len = math.sqrt(sum(c * c for c in light))
    lx, ly, lz = (c / l_len for c in light)
    eps = 0.02
    shadow_faces = [f for f, m in zip(out_f, out_m) if m == raster.SHADOW_MATERIAL]
    assert len(shadow_faces) == 1
    used = set(top)
    for idx in shadow_faces[0]:
        sx, sy, sz = out_v[idx]
        assert sy == pytest.approx(ground_y + eps, abs=1e-12)
        matched = False
        for vi in used:
            vx, vy, vz = verts[vi]
            t = (vy - ground_y) / ly
            assert t >= 0
            if sx == pytest.approx(vx - lx * t, abs=1e-9) and sz == pytest.approx(vz - lz * t, abs=1e-9):
                # inverse map: shadow + t*light - eps lands back on the source vertex
                assert sy - eps + ly * t == pytest.approx(vy, abs=1e-9)
                assert sx + lx * t == pytest.approx(vx, abs=1e-9)
                assert sz + lz * t == pytest.approx(vz, abs=1e-9)
                matched = True
        assert matched
    # no shadows when disabled, and faces not facing the light cast none
    _, f_off, m_off, _ = raster.with_ground(
        verts, [top], ["body"], {}, ground_y=ground_y, half_extent=half, cells=cells, light_dir=light, shadows=False
    )
    assert raster.SHADOW_MATERIAL not in m_off
    bottom = (4, 7, 6, 5)  # downward normal
    _, f_btm, m_btm, _ = raster.with_ground(
        verts, [bottom], ["body"], {}, ground_y=ground_y, half_extent=half, cells=cells, light_dir=light, shadows=True
    )
    assert raster.SHADOW_MATERIAL not in m_btm
    # grouped path: one convex shadow hull from all 8 vertices
    _, f_grp, m_grp, _ = raster.with_ground(
        verts, [], [], {}, ground_y=ground_y, half_extent=half, cells=cells, light_dir=light, groups=[(0, 8)]
    )
    hull_faces = [f for f, m in zip(f_grp, m_grp) if m == raster.SHADOW_MATERIAL]
    assert len(hull_faces) == 1 and len(hull_faces[0]) >= 3


# -- 4. PNG filter inverses (colony/checks.py) ------------------------------


def _spec_paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _forward_filter(row: bytearray, prev: bytes, ft: int, ch: int) -> bytearray:
    out = bytearray(len(row))
    for i in range(len(row)):
        a = row[i - ch] if i >= ch else 0
        b = prev[i]
        c = prev[i - ch] if i >= ch else 0
        if ft == 0:
            pred = 0
        elif ft == 1:
            pred = a
        elif ft == 2:
            pred = b
        elif ft == 3:
            pred = (a + b) >> 1
        else:
            pred = _spec_paeth(a, b, c)
        out[i] = (row[i] - pred) & 0xFF
    return out


def test_paeth_predictor_matches_the_png_specification():
    rng = _rng(13)
    corners = [(0, 0, 0), (255, 255, 255), (0, 255, 0), (255, 0, 255), (128, 128, 128), (10, 250, 200)]
    for a, b, c in corners + [tuple(rng.randint(0, 255) for _ in range(3)) for _ in range(20000)]:
        assert checks._paeth(a, b, c) == _spec_paeth(a, b, c)


def test_every_png_unfilter_is_the_inverse_of_the_spec_filter():
    rng = _rng(14)
    for ch in (1, 2, 3, 4):
        stride = 4 * ch
        for ft in range(5):
            unfilter = checks._PNG_UNFILTERS[ft]
            for _ in range(40):
                prev = bytes(rng.randint(0, 255) for _ in range(stride))
                row = bytearray(rng.randint(0, 255) for _ in range(stride))
                encoded = _forward_filter(row, prev, ft, ch)
                line = bytearray(encoded)
                unfilter(line, bytearray(prev), ch)
                assert bytes(line) == bytes(row), (ch, ft)


# -- 5. colony text gates (colony/checks.py) -------------------------------


def test_normalise_text_is_idempotent_and_only_produces_lowercase_words():
    rng = _rng(15)
    samples = ["", "  ", "Hello, World! 123", "Café — naïve", "A/B: 3.14 & 42%", "don't stop—go"]
    alphabet = " abcXYZ0123456789.,;:!?'-–—…\t\n()[]{}éü$%&/"
    for _ in range(300):
        samples.append("".join(rng.choice(alphabet) for _ in range(rng.randint(0, 80))))
    for text in samples:
        once = checks.normalise_text(text)
        twice = checks.normalise_text(once)
        assert twice == once
        assert once == once.lower()
        for ch in once:
            assert ch.islower() or ch.isdigit() or ch == " "
        assert checks.word_count(text) == len(checks.words(text))
        assert checks.word_count("") == 0


def test_sentence_overlap_is_a_symmetric_jaccard_metric():
    rng = _rng(16)
    for _ in range(200):
        vocab = ["alpha", "beta", "gamma", "delta", "eps"]
        a = checks.normalise_text(" ".join(rng.choice(vocab) for _ in range(rng.randint(0, 8))))
        b = checks.normalise_text(" ".join(rng.choice(vocab) for _ in range(rng.randint(0, 8))))
        o = checks.sentence_overlap(a, b)
        assert 0.0 <= o <= 1.0
        assert o == pytest.approx(checks.sentence_overlap(b, a), abs=1e-12)
        sa, sb = set(checks.words(a)), set(checks.words(b))
        if sa and sb:
            assert o == pytest.approx(len(sa & sb) / len(sa | sb), abs=1e-12)
            if a == b:
                assert o == pytest.approx(1.0)
        else:
            assert o == 0.0
        if sa and sb and not (sa & sb):
            assert o == 0.0


def _reading_issues(text: str, duration: float):
    return checks.reading_speed_issues(text, duration, "narration")


def test_reading_speed_gate_is_exactly_the_stated_threshold_and_monotone_in_duration():
    word = "word "
    for duration in (0.0, -3.0, 1.0, 5.0, 10.0, 60.0, 600.0):
        limit = max(3.0, checks.MAX_WORDS_PER_SECOND * duration) + 0.05
        for n in range(0, 40):
            text = word * n
            issues = _reading_issues(text, duration)
            expected = duration > 0 and checks.word_count(text) > limit
            assert bool(issues) == expected, (duration, n, issues)
    # boundary at exactly 28 words in 10 s: 2.8 * 10 = 28 -> allowed; 29 -> flagged
    assert _reading_issues(word * 28, 10.0) == []
    assert _reading_issues(word * 29, 10.0) != []
    # monotone: an issue at duration d is also an issue at every shorter duration
    rng = _rng(17)
    d = rng.uniform(1.0, 30.0)
    text = word * rng.randint(25, 80)
    if _reading_issues(text, d):
        for k in range(1, 20):
            assert _reading_issues(text, d * k / 20.0) != []


def test_number_gate_flags_exactly_the_numbers_absent_from_the_sources():
    rng = _rng(18)
    for _ in range(200):
        allowed = [rng.choice(["2026", "42", "3.5", "7", "1080"]) for _ in range(rng.randint(0, 4))]
        text = " ".join(rng.choice(["the", "2026", "42", "3.5", "7", "99", "1080", "0.5", "12"]) for _ in range(rng.randint(0, 12)))
        source = " ".join(allowed)
        issues = checks.number_issues(text, source, "narration")
        nums_text = checks._NUMBER_RE.findall(text)
        allowed_set = set(checks._NUMBER_RE.findall(source))
        offending = [n for n in nums_text if n not in allowed_set]
        assert len(issues) == len(offending)
        for issue in issues:
            assert issue.code == "invented_number"
            assert any(f"Number {n!r} does not appear" in issue.message for n in offending)


def test_placeholder_gate_flags_unfilled_template_markers_only():
    for marker in ("[TODO]", "TODO", "TBD", "LOREM IPSUM", "{{name}}", "{topic}", "Scene 4", "Part 2", "xxx"):
        issues = checks.placeholder_issues(f"A moment by the sea. {marker}")
        assert issues, marker
    assert checks.placeholder_issues("A finished sentence about the sea and its tides.") == []


# -- 6. vector timing and segmentation (production/vector_line.py) --------


def test_split_frames_is_an_exact_balanced_partition_of_the_target_frames():
    durations = [8, 8.5, 9, 12, 15, 16, 20, 30, 32, 60, 180, 600, 900, 3600, MAX_DURATION_SECONDS]
    for total in durations:
        target = round(total * FPS)
        for count in (3, 7, 8, 36, 100, 365, 1080):
            if count > target:
                continue
            parts = split_frames(total, count)
            assert len(parts) == count
            assert sum(parts) == target
            assert all(p >= 0 for p in parts)
            assert max(parts) - min(parts) <= 1
            assert all(p * 1.0 == int(p) for p in parts)


def test_scene_count_is_always_within_bounds_and_follows_the_auto_rule():
    for total in list(range(8, 120)) + [180, 240, 600, 900, 3600, MAX_DURATION_SECONDS]:
        brief = VectorBrief(idea="harbour film", duration_seconds=float(total))
        n = scene_count_for(brief)
        longest = max(3, min(MAX_SCENES, int(total * FPS // MIN_SCENE_FRAMES)))
        assert 3 <= n <= min(MAX_SCENES, longest)
        if total <= 32:
            auto = round(total / 4)
        else:
            auto = 8 + round((total - 32) / 10)
        assert n == max(3, min(MAX_SCENES, longest, auto))
        # every scene gets at least MIN_SCENE_FRAMES? only when count allows
        parts = split_frames(float(total), n)
        assert sum(parts) == round(total * FPS)
    # explicit request is clamped into [3, longest] and bad input falls back to auto
    longest = max(3, min(MAX_SCENES, int(300.0 * FPS // MIN_SCENE_FRAMES)))
    auto = max(3, min(MAX_SCENES, longest, 8 + round((300 - 32) / 10)))
    for requested in (1, 2, 35, 500, 99999, "12"):
        b = VectorBrief(idea="harbour film", duration_seconds=300.0, answers={"scene_count": requested})
        assert scene_count_for(b) == max(3, min(longest, int(requested)))
    for bad in ("abc", "", "0.5", None):
        b = VectorBrief(idea="harbour film", duration_seconds=300.0, answers={} if bad is None else {"scene_count": bad})
        assert scene_count_for(b) == auto
    # 3 hours gives exactly the 1080-scene cap
    assert scene_count_for(VectorBrief(idea="harbour film", duration_seconds=float(MAX_DURATION_SECONDS))) == 1080
    assert MAX_DURATION_SECONDS == 10800


def test_sample_indices_are_strictly_increasing_and_hit_both_ends():
    for count in range(1, 61):
        for limit in range(2, 31):
            got = _sample_indices(count, limit)
            assert len(got) == min(count, limit)
            assert all(0 <= i < count for i in got)
            assert all(a < b for a, b in zip(got, got[1:]))
            assert got[0] == 0
            assert got[-1] == count - 1
            if count <= limit:
                assert got == list(range(count))
    # a single sample is always one valid index (the helper keeps the last scene)
    for count in range(1, 20):
        got = _sample_indices(count, 1)
        assert len(got) == 1 and 0 <= got[0] < count
    assert _sample_indices(0, 5) == []
    assert _sample_indices(5, 0) == []


@pytest.mark.parametrize("count", [1, 2, 3, 4, 8, 12, 36, 100])
def test_fallback_beats_has_exact_count_and_safe_word_bounds(count):
    rng = _rng(19 + count)
    ideas = [
        "tiny",
        "one two",
        "a short idea about the sea",
        " ".join(f"word{i}" for i in range(600)),
        "Harbour film about cranes, ships and gulls.",
    ]
    ideas += [" ".join(f"w{i}" for i in range(rng.randint(1, 30))) for _ in range(30)]
    for idea in ideas:
        beats = _fallback_beats(idea, count)
        assert len(beats) == count
        for beat in beats:
            n = len(beat.split())
            assert 3 <= n <= 60, (count, n, beat[:60])
        joined = " ".join(beats).lower().split()
        source = {w.lower() for w in idea.split()} | {"idea"}
        assert set(joined) <= source


def test_segment_frames_reads_the_environment_and_defaults_safely(monkeypatch):
    monkeypatch.delenv("PVSE_RENDER_SEGMENT_SECONDS", raising=False)
    assert _segment_frames() == RENDER_SEGMENT_SECONDS * FPS
    monkeypatch.setenv("PVSE_RENDER_SEGMENT_SECONDS", "90")
    assert _segment_frames() == 90 * FPS
    monkeypatch.setenv("PVSE_RENDER_SEGMENT_SECONDS", "0.1")
    assert _segment_frames() == max(1, round(0.1 * FPS))
    for bad in ("", "  ", "abc", "0", "-5", "nan"):
        monkeypatch.setenv("PVSE_RENDER_SEGMENT_SECONDS", bad)
        assert _segment_frames() == RENDER_SEGMENT_SECONDS * FPS, bad


def test_render_segmented_partitions_frames_exactly_and_removes_parts(monkeypatch, tmp_path):
    cases = {
        1: (0, 1, 3),
        7: (0, 1, 7, 8, 20),
        100: (0, 99, 100, 101, 250, 5401),
        1800: (0, 1799, 1800, 1801, 5400, 5401, 10800, 10801),
    }
    for segment, totals in cases.items():
        monkeypatch.setenv("PVSE_RENDER_SEGMENT_SECONDS", str(segment / FPS))
        for total in totals:
            ws = tmp_path / f"ws_{segment}_{total}"
            ws.mkdir(parents=True)
            out = ws / "video.mp4"
            calls = []

            def fake_render(props, workspace, output_path, frame_range=None):
                calls.append(frame_range)
                Path(output_path).write_bytes(f"part{frame_range}".encode())
                return Path(output_path)

            def fake_concat(parts, output):
                Path(output).write_bytes(b"".join(Path(p).read_bytes() for p in parts))
                (Path(parts[0]).parent / "concat-parts.txt").write_text("list")
                return Path(output)

            monkeypatch.setattr(vector_line, "_default_render", fake_render)
            monkeypatch.setattr(vector_line, "_concat_videos", fake_concat)
            result = _render_segmented({"durationInFrames": total}, ws, out)
            assert Path(result) == out and out.exists()
            if total <= segment:
                assert calls == [None]
            else:
                # frame ranges form an exact partition of [0, total)
                assert calls[0][0] == 0
                assert calls[-1][1] == total
                for (s0, e0), (s1, e1) in zip(calls, calls[1:]):
                    assert e0 == s1
                    assert 0 < e0 - s0 <= segment
                assert sum(e - s for s, e in calls) == total
                assert all(e - s == segment for s, e in calls[:-1])
            leftovers = [p for p in ws.rglob("*") if p.is_file() and p != out]
            assert leftovers == [], (segment, total, leftovers)


# -- 7. GPU quota accounting (gpu/config.py) --------------------------------


def test_gpu_quota_accounting_is_additive_bounded_and_resets_by_iso_week(monkeypatch, tmp_path):
    monkeypatch.setenv("PVSE_DATA_DIR", str(tmp_path))
    t0 = datetime(2026, 12, 21, 9, 0, tzinfo=timezone.utc)  # Monday 2026-W52
    gpu_config.record_start("job-1", "pvse/render", started=t0, account="alice")
    mid = t0 + timedelta(minutes=30)
    q = gpu_config.quota_summary(now=mid, account="alice")
    assert q["week"] == "2026-W52"
    assert q["used_hours"] == pytest.approx(0.5, abs=1e-3)
    assert q["remaining_hours"] == pytest.approx(q["limit_hours"] - 0.5, abs=1e-2)
    assert q["exhausted"] is False
    assert q["percent"] == pytest.approx(round(100.0 * 0.5 / q["limit_hours"], 1), abs=0.11)
    # running jobs never count time before they started
    assert gpu_config.quota_summary(now=t0 - timedelta(hours=1), account="alice")["used_hours"] == 0.0
    gpu_config.record_finish("job-1", "done", seconds=1800)
    after = gpu_config.quota_summary(now=mid + timedelta(hours=5), account="alice")
    assert after["used_hours"] == pytest.approx(0.5, abs=1e-3)
    # a job in another ISO week does not count
    gpu_config.record_start("job-2", "pvse/render", started=datetime(2026, 12, 28, 1, 0, tzinfo=timezone.utc), account="alice")
    q2 = gpu_config.quota_summary(now=datetime(2026, 12, 29, 1, 0, tzinfo=timezone.utc), account="alice")
    assert q2["week"] == "2026-W53" and q2["jobs"] == 1
    # exactly the weekly limit -> remaining 0 and exhausted; over it stays clamped at 0
    limit = q["limit_hours"]
    gpu_config.record_start("job-3", "pvse/render", started=datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc), account="bob")
    gpu_config.record_finish("job-3", "done", seconds=limit * 3600)
    q3 = gpu_config.quota_summary(now=mid, account="bob")
    assert q3["remaining_hours"] == 0.0 and q3["exhausted"] is True and q3["percent"] == 100.0
    gpu_config.record_start("job-4", "pvse/render", started=datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc), account="carol")
    gpu_config.record_finish("job-4", "done", seconds=(limit + 4) * 3600)
    q4 = gpu_config.quota_summary(now=mid, account="carol")
    assert q4["remaining_hours"] == 0.0 and q4["exhausted"] is True and q4["percent"] > 100.0


def test_iso_week_boundaries_follow_iso_8601():
    cases = {
        "2026-12-21": "2026-W52",  # Monday
        "2026-12-27": "2026-W52",  # Sunday ends the week
        "2026-12-28": "2026-W53",  # Monday starts a new week
        "2027-01-03": "2026-W53",  # Sunday still belongs to 2026-W53
        "2027-01-04": "2027-W01",
        "2027-01-01": "2026-W53",
    }
    for day, week in cases.items():
        d = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
        assert gpu_config.iso_week(d) == week
