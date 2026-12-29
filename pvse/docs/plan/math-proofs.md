# Math proof register (PVSE Studio, pure-computation core)

Every item below is checked by `tests/unit/test_math_proofs.py` (31 tests, 41 with
parametrisation). Method: exhaustive enumeration over small finite domains plus
seeded deterministic sweeps (one fixed seed per test) for continuous domains.
`hypothesis` is not installed, so no property-based fuzzer is used. All proofs
assert the contract against the real engine code — no re-implementation.

Run: `.venv/bin/python -m pytest tests/unit/test_math_proofs.py -q -o addopts=""`

| Element | Invariant proved | Test |
|---|---|---|
| `scene3d/math3d.py` cross product | anticommutative, bilinear, orthogonal to both inputs, Lagrange identity | `test_cross_product_...` |
| `v_norm` | idempotent, unit length (within 1e-12), zero maps to zero | `test_v_norm_...` |
| rotation matrices | orthogonal (`RᵀR = I`), `det = 1`, angle sweep | `test_rotations_...` |
| `compose` | equals `T · R · S` applied to points | `test_compose_...` |
| matrix inverse | two-sided inverse, singular matrix raises `ValueError` | `test_matrix_inverse_...` |
| matrix multiplication | associative, consistent order | `test_matrix_multiplication_...` |
| `look_at` | rigid motion (inverse = transpose); eye → origin, target on −z at distance | `test_look_at_...` |
| perspective projection | near plane → −1, far plane → +1, strictly monotonic in depth, x scale `f/aspect` | `test_perspective_...` |
| `scene3d/timeline.py` | frame ↔ seconds round trip on integers, `at()` clamped | `test_timeline_...` |
| `orbit_camera` | camera stays on a circle of given radius around target | `test_orbit_camera_...` |
| `CameraTrack` | piecewise-linear between keyframes, clamped outside | `test_camera_track_...` |
| `raster._hull2d` | strictly convex CCW hull containing every input; collinear → 2-point segment; < 3 distinct → `[]` | `test_hull2d_...` |
| `_clip_near` | exact cut on z = near plane, vertices interpolated linearly | `test_clip_near_...` |
| `_fill_triangle` coverage | a pixel is written iff its centre (px+0.5, py+0.5) has all barycentric weights ≥ 0 | `test_fill_triangle_covers_...` |
| barycentric weights | partition of unity, reproduce all three vertices | `test_barycentric_...` |
| `_fill_triangle` depth & alpha | zbuf holds linear 1/w interpolation; alpha blend equals `a·src + (1−a)·dst`; degenerate triangle no-op | `test_fill_triangle_writes_...` |
| `with_ground` | tiles cover the square exactly (area = cells²·step² = (2·half_extent)²); shadows project along the normalised light ray onto `ground_y + 0.02`; inverse mapping recovers the vertex; back-facing faces and disabled shadows cast none | `test_with_ground_...` |
| `colony/checks._paeth` | matches the PNG spec predictor (corners + 20 000 random triples) | `test_paeth_...` |
| `colony/checks._PNG_UNFILTERS` | each of the 5 filters is the exact inverse of the spec forward filter for channels 1–4 (40 random rows each) | `test_every_png_unfilter_...` |
| `normalise_text` | idempotent, lowercase word tokens | `test_normalise_text_...` |
| `sentence_overlap` | symmetric Jaccard in [0, 1] | `test_sentence_overlap_...` |
| `reading_speed_issues` | flags iff `duration > 0` and `word_count > max(3, 2.8·duration) + 0.05`; monotone in duration | `test_reading_speed_gate_...` |
| `number_issues` | flags exactly the numbers not present in the allowed source | `test_number_gate_...` |
| `placeholder_issues` | flags only the listed template markers (`{}`, `[]`, `Scene N`, `Part N`, todo/tbd/placeholder/lorem ipsum/xxx) | `test_placeholder_gate_...` |
| `vector_line.split_frames` | balanced exact partition of `round(total·30)` frames, parts differ by ≤ 1 | `test_split_frames_...` |
| `scene_count_for` | always inside `[3, min(1080, longest)]`; follows the auto rule (≤32 s: `round(T/4)`, else `8 + round((T−32)/10)`); bad input falls back to auto; 3 h → 1080 | `test_scene_count_...` |
| `_sample_indices` | strictly increasing, length `min(count, limit)`, ends at 0 and count−1; `limit == 1` returns the last index uniformly | `test_sample_indices_...` |
| `_fallback_beats` | exactly `count` beats, each 3–60 words, words drawn from the brief | `test_fallback_beats_...` |
| `_segment_frames` | parses `PVSE_RENDER_SEGMENT_SECONDS`; unset/empty/junk/≤0/NaN → default `RENDER_SEGMENT_SECONDS·FPS` | `test_segment_frames_...` |
| `_render_segmented` | frame ranges partition `[0, total)` exactly, contiguous, all but last equal to the segment; short videos make one call with `frame_range=None`; part files are removed after concat | `test_render_segmented_...` |
| `gpu/config.py` quota ledger | additive seconds, remaining clamped at 0, running job counts only after start, other ISO weeks excluded, percent may exceed 100; ISO-8601 week boundaries (2026-W52/W53, 2027-W01) | `test_gpu_quota_...`, `test_iso_week_...` |

Result on 2026-12-28: `tests/unit/test_math_proofs.py` → 41 collected;
full suite `.venv/bin/python -m pytest tests/unit tests/integration tests/schemas -q` → 825 passed,
coverage 90.57% (90% gate reached).

## Not proved (empirical or outside the pure core)

- LLM-backed stages (planning, script, colony critics): nondeterministic outputs;
  gated by the checks above, not formally provable.
- Remotion/Chrome rendering and ffmpeg encoding: verified by end-to-end runs
  (video probe), not by proof.
- HTTP concurrency, job store and filesystem atomicity: covered by functional tests.
- Windows installer runtime and Electron packaging: cannot be executed on this Linux
  machine; built and inspected only.
