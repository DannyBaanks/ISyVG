"""M3 gates: 4 contiguous beats covering exactly the 360 drawings, every beat has
action (>= 2 distinct character states), the two cuts switch set-up, the camera
has two real moves (pan in beats 1-2, crane in beat 4), cuts match on action."""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "anime30_gen", Path(__file__).resolve().parents[1] / "examples" / "anime30_gen.py")
G = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(G)


def test_beats_cover_exactly_360_drawings_contiguously():
    assert len(G.BEATS) == 4
    assert G.BEATS[0][1] == 0 and G.BEATS[-1][2] == G.DRAWINGS == 360
    for (_, _, end, _), (_, start, _, _) in zip(G.BEATS, G.BEATS[1:]):
        assert end == start


def test_every_beat_has_action():
    for name, a, b, _ in G.BEATS:
        states = {G.character_state(f) for f in range(a, b)}
        assert len(states) >= 2, name


def test_cuts_switch_setup():
    for c in G.CUTS:
        assert G.setup_at(c - 1) != G.setup_at(c)
    assert {G.setup_at(f) for f in range(360)} == {"wide", "medium"}


def test_cuts_match_on_action():
    # same rig, same shot time: the arm tip moves no more than one in-between step
    for c in G.CUTS:
        a = G.rig.arm_loop_at((c - 1) / 360)[5]
        b = G.rig.arm_loop_at(c / 360)[5]
        assert math.hypot(b[0] - a[0], b[1] - a[1]) <= 0.25 * G.rig.LIMB


def test_camera_has_two_moves():
    wide = G.build().wide
    t1, t2 = G.CUTS[0] / 360, G.CUTS[1] / 360
    pan = [wide.value("camera", "cam_x", t, 0.0) for t in (0.0, t1 / 2, t1)]
    crane = [wide.value("camera", "cam_y", t, 0.0) for t in (t2, (t2 + 1) / 2, 359 / 360)]
    assert pan[0] < pan[1] < pan[2]
    assert crane[0] < crane[1] < crane[2]
    # and they do not overlap: no crane during the pan, pan holds during the crane
    assert wide.value("camera", "cam_y", t1, 0.0) == 0.0
    assert wide.value("camera", "cam_x", t2, 0.0) == wide.value("camera", "cam_x", 1.0, 0.0)


def test_hair_follows_the_head_late_and_overshoots():
    wide = G.build().wide
    head = lambda t: wide.value("cabeza", "rot", t, 0.0)      # noqa: E731
    hair = lambda t: wide.value("pelo_largo", "rot", t, 0.0)  # noqa: E731
    start = 0.18                          # head starts tilting toward +6 deg here
    probe = start + G.HAIR_LAG / 2        # head is moving, hair has not reacted yet
    assert head(probe) > 0.0 and hair(probe) == 0.0             # lag: hair starts late
    peak = 0.26 + G.HAIR_LAG
    assert hair(peak) > 6.0                                     # overshoot past the head
    assert abs(hair(peak + G.HAIR_SETTLE) - 6.0) < 1e-9         # and settles on it


def test_cel_shade_is_on_the_side_away_from_the_sun():
    syms = {s.name: s for s in G.girl_symbols(1.0)}
    shade = next(sh for sh in syms["cabeza"].shapes if sh.id == "cara_s")
    xs = [shade.start[0]] + [seg[-2] for seg in shade.segs]
    sun_x = G.bg.SUN[0] - G.WIDE_FEET[0]   # sun relative to the girl: positive = right
    assert sun_x > 0 and max(xs) < 0
