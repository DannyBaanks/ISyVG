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
