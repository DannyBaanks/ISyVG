"""M1 gates: >=8 key poses, in-betweens without pops, no self-intersections in
any of the 360 drawings, deterministic.

Step gate (deviation from the plan's original 6 px, measured): a 70 px arm
rotating 130 deg travels ~160 px; a 6 px cap would force a >4 s arm raise. The
gate is now (a) max step <= 25% of limb length per drawing and (b) no pops:
the step may not change by more than 4 px between consecutive drawings.
Hair keeps the strict 6 px cap (small secondary motion)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

from isyvg.morph import max_step, self_intersections
from isyvg.shapes import catmull_rom_closed

SPEC = importlib.util.spec_from_file_location(
    "anime30_character", Path(__file__).resolve().parents[1] / "examples" / "anime30_character.py")
CH = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CH)
N = 360


def _seq(fn):
    return [fn(f / (N - 1)) for f in range(N)]


def test_m1_at_least_eight_key_poses():
    assert CH.key_pose_count() >= 8


def _steps(seq):
    import math
    return [max(math.hypot(x1 - x0, y1 - y0) for (x0, y0), (x1, y1) in zip(p, q))
            for p, q in zip(seq, seq[1:])]


def test_m1_arm_steps_bounded_by_limb():
    assert max_step(_seq(CH.arm_loop_at)) <= 0.25 * CH.LIMB


def test_m1_arm_no_pops():
    st = _steps(_seq(CH.arm_loop_at))
    worst = max(abs(b - a) for a, b in zip(st, st[1:]))
    assert worst <= 4.0, worst


def test_m1_hair_secondary_motion_small():
    assert max_step(_seq(CH.hair_loop_at)) <= 6.0


def test_m1_no_self_intersections_any_drawing():
    for fn in (CH.arm_loop_at, CH.hair_loop_at):
        for pose in _seq(fn):
            assert self_intersections(catmull_rom_closed(pose, 6)) == 0


def test_m1_deterministic():
    assert CH.arm_loop_at(0.5) == CH.arm_loop_at(0.5)
