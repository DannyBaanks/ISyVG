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
    for f in (0, MOD.DRAWINGS - 1):
        run(sc.frame_program(f, MOD.DRAWINGS))


def test_drawings_are_deterministic():
    a = MOD.build().frame_program(120, MOD.DRAWINGS)
    b = MOD.build().frame_program(120, MOD.DRAWINGS)
    assert a == b
