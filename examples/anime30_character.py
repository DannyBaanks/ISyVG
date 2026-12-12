"""M1: character silhouettes as morphing key poses (arm and hair), frame by frame.

Each pose is a closed control-point loop in LOCAL coordinates (origin = pivot).
`arm_loop_at(t)` and `hair_loop_at(t)` return the in-between loop for shot time t
in [0,1]. The arm is a rig: the bone angle is eased (so the hand travels on an
ARC) and the shape is morphed in bone space (elbow bend, open hand, wrist flick).
Lerping a rotated pose point by point would cut chords, shrink the arm mid-way
and flip its winding; the M1 tests caught exactly that. Hair is pure shape morph.
"""

from __future__ import annotations

import math

from isyvg.easing import ease
from isyvg.morph import morph

# --- arm rig: bone angle (degrees, scene convention) + shape in BONE space ---
# Bone space: shoulder at origin, arm hangs down (+y). All shapes share point
# count AND winding (right side down, left side up), so morphs never flip.
ARM_REST = [(-7, 0), (7, 0), (8, 30), (7, 52), (10, 60), (3, 70), (-6, 64), (-6, 52), (-7, 30)]
ARM_ANTIC = [(-7, 0), (7, 0), (9, 28), (2, 48), (4, 57), (-3, 64), (-10, 57), (-10, 47), (-6, 28)]
ARM_OPEN = [(-7, 0), (7, 0), (7, 30), (6, 52), (12, 58), (4, 74), (-9, 66), (-6, 52), (-7, 30)]
ARM_FLICK = [(-7, 0), (7, 0), (7, 30), (8, 50), (16, 52), (14, 64), (2, 62), (-4, 52), (-7, 30)]
LIMB = max((x * x + y * y) ** 0.5 for x, y in ARM_REST)

# --- hair back: 8 control points around the head (origin = neck) ---
HAIR_REST = [(0, 0), (34, -4), (52, 26), (54, 62), (0, 74), (-54, 62), (-52, 26), (-34, -4)]
HAIR_SWEPT_L = [(0, 0), (30, -6), (52, 20), (60, 58), (14, 70), (-40, 60), (-60, 28), (-38, -6)]
HAIR_SWEPT_R = [(0, 0), (38, -2), (58, 26), (50, 62), (-8, 78), (-58, 64), (-50, 24), (-30, -2)]
HAIR_SETTLE = [(0, 0), (34, -4), (53, 27), (54, 62), (0, 74), (-54, 62), (-52, 26), (-34, -4)]

KEYS_ARM = [  # (t, bone angle in degrees, shape); in-out cubic between keys
    (0.00, 0.0, ARM_REST), (0.26, 0.0, ARM_REST), (0.30, 12.0, ARM_ANTIC),
    (0.39, -120.0, ARM_OPEN), (0.43, -100.0, ARM_FLICK), (0.47, -125.0, ARM_OPEN),
    (0.51, -100.0, ARM_FLICK), (0.55, -125.0, ARM_OPEN), (0.59, -100.0, ARM_FLICK),
    (0.63, -120.0, ARM_OPEN), (0.70, -120.0, ARM_OPEN), (0.80, 0.0, ARM_REST),
    (1.00, 0.0, ARM_REST),
]
KEYS_HAIR = [
    (0.00, HAIR_REST), (0.20, HAIR_REST), (0.35, HAIR_SWEPT_L), (0.55, HAIR_SWEPT_R),
    (0.75, HAIR_SWEPT_L), (0.90, HAIR_SETTLE), (1.00, HAIR_SETTLE),
]
EASE = "ease_in_out_cubic"


def _pose_at(keys, t: float):
    if not (0.0 <= t <= 1.0):
        raise ValueError(f"t out of [0,1]: {t!r}")
    for (t0, p0), (t1, p1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            if t1 == t0:
                return [tuple(map(float, q)) for q in p1]
            u = (t - t0) / (t1 - t0)
            return morph(p0, p1, u, EASE)
    return [tuple(map(float, q)) for q in keys[-1][1]]


def _rotate(pts, deg: float):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(x * ca - y * sa, x * sa + y * ca) for x, y in pts]


def arm_loop_at(t: float):
    """Arcs, not chords: the bone angle is eased, the shape is morphed in bone space."""
    if not (0.0 <= t <= 1.0):
        raise ValueError(f"t out of [0,1]: {t!r}")
    for (t0, a0, s0), (t1, a1, s1) in zip(KEYS_ARM, KEYS_ARM[1:]):
        if t0 <= t <= t1:
            u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            angle = a0 + (a1 - a0) * ease(EASE, u)
            return _rotate(morph(s0, s1, u, EASE), angle)
    return _rotate(KEYS_ARM[-1][2], KEYS_ARM[-1][1])


def hair_loop_at(t: float):
    return _pose_at(KEYS_HAIR, t)


def key_pose_count() -> int:
    """Distinct drawn key poses: (angle, shape) pairs for the arm + hair shapes."""
    arm = {(a, tuple(sh)) for _, a, sh in KEYS_ARM}
    hair = {tuple(p) for _, p in KEYS_HAIR}
    return len(arm) + len(hair)
