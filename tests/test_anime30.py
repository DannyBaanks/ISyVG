"""Anime 30 s shot: one-shot scene validates, first/last drawings pass the core,
and the build is deterministic."""

from __future__ import annotations

import importlib.util
from pathlib import Path

from isyvg import run

SPEC = importlib.util.spec_from_file_location(
    "anime30_gen", Path(__file__).resolve().parents[1] / "examples" / "anime30_gen.py")
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


def test_one_shot_scene_validates_first_and_last():
    sc = MOD.build()
    assert sc.loop is False
    for f in (0, 140, MOD.DRAWINGS - 1):   # 140 = mid-wave
        run(MOD.drawing(sc, f))


def test_drawings_are_deterministic():
    a = MOD.drawing(MOD.build(), 120)
    b = MOD.drawing(MOD.build(), 120)
    assert a == b


def test_every_drawing_passes_core():
    """All 360 drawings stay inside the canvas and pass the core (no OUT_OF_CANVAS)."""
    sc = MOD.build()
    for f in range(MOD.DRAWINGS):
        run(MOD.drawing(sc, f))
