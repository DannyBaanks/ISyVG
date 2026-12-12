"""M0 gates: organic shapes and morph. Pure Python; runs anywhere.

G1 deterministic; G2 endpoints exact and monotone-ish; G3 no self-intersections
for a convex-ish morph; G4 step bound; G5 ISyVG validity through a Scene; G6 fail-closed.
"""

from __future__ import annotations

import math

import pytest

from isyvg import run
from isyvg.morph import MorphError, max_step, morph, self_intersections
from isyvg.scene import Instance, Scene, Symbol
from isyvg.shapes import ShapeError, catmull_rom_closed, pose_shape

# two 8-point blob poses, same correspondence
A = [(math.cos(k * math.tau / 8) * 40, math.sin(k * math.tau / 8) * 25 - 60) for k in range(8)]
B = [(math.cos(k * math.tau / 8) * 25, math.sin(k * math.tau / 8) * 40 - 60) for k in range(8)]


def test_g1_deterministic():
    assert catmull_rom_closed(A, 6) == catmull_rom_closed(A, 6)
    assert morph(A, B, 0.37) == morph(A, B, 0.37)


def test_g2_endpoints_exact():
    assert morph(A, B, 0.0) == [tuple(map(float, p)) for p in A]
    end = morph(A, B, 1.0)
    for (x, y), (bx, by) in zip(end, B):
        assert math.isclose(x, bx, abs_tol=1e-9) and math.isclose(y, by, abs_tol=1e-9)


def test_g2_sampled_loop_passes_through_control_points():
    loop = catmull_rom_closed(A, 4)
    for k, p in enumerate(A):
        q = loop[k * 4]
        assert math.isclose(q[0], p[0], abs_tol=1e-9) and math.isclose(q[1], p[1], abs_tol=1e-9)


def test_g3_no_self_intersections_during_morph():
    loop_pts = catmull_rom_closed(A, 6)
    assert self_intersections(loop_pts) == 0
    seq = [catmull_rom_closed(morph(A, B, k / 12), 6) for k in range(13)]
    assert all(self_intersections(s) == 0 for s in seq)


def test_g4_per_frame_step_bounded():
    seq = [morph(A, B, k / 24) for k in range(25)]
    # 40 units of travel over 24 frames: no point should jump more than 4 units per frame
    assert max_step(seq) <= 4.0


def test_g5_shape_in_scene_passes_core():
    sc = Scene(200, 200, "#ffffff", {"clear": "#00000000", "ink": "#101010", "fill": "#ff99cc"})
    sc.add_symbol(Symbol("blob", [pose_shape("b", morph(A, B, 0.5), 4,
                                             stroke="ink", width=1.5, fill="fill")]))
    sc.add_instance(Instance("i", "blob", "p", z=0.5, pivot=(0, 0), tx=100, ty=150))
    run(sc.frame_program(0, 1))


@pytest.mark.parametrize("bad", [
    [(0, 0), (1, 1)],                       # too few points
    [(0, 0), (1, 1), (float("nan"), 2)],    # non-finite
    [(0, 0), (1, 1), (2, 2, 3)],            # wrong arity
    [(0, 0), (1, 1), (True, 2)],            # bool is not a number
])
def test_g6_bad_pose_rejected(bad):
    with pytest.raises(MorphError):
        morph(bad, A, 0.5)
    with pytest.raises(ShapeError):
        catmull_rom_closed(bad, 4)


def test_g6_length_mismatch_rejected():
    with pytest.raises(MorphError):
        morph(A, A[:5], 0.5)


def test_g6_bad_samples_and_easing():
    with pytest.raises(ShapeError):
        catmull_rom_closed(A, 0)
    with pytest.raises(ValueError):
        morph(A, B, 0.5, easing="nope")
    with pytest.raises(ValueError):
        morph(A, B, 1.5)
