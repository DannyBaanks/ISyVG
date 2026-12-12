"""M2 gates: deterministic bytes, real sky gradient (not 4 flat bands), soft
haze (alpha ramps up with no hard edge), seeded texture present, canvas-safe."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from isyvg import run
from isyvg.scene import Instance, Scene

EX = Path(__file__).resolve().parents[1] / "examples"
sys.path.insert(0, str(EX))
SPEC = importlib.util.spec_from_file_location("anime30_background", EX / "anime30_background.py")
BG = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BG)


def _program():
    pal = {"clear": "#00000000", "ink": "#1d1530", **BG.palette()}
    sc = Scene(BG.W, BG.H, "#000000", pal, loop=False)
    # sun and cloud are centred on their origin; place them as the shot does
    place = {"sol": (BG.SUN[0], BG.SUN[1]), "nube": (180.0, 90.0)}
    for sym in BG.background_symbols():
        sc.add_symbol(sym)
        tx, ty = place.get(sym.name, (0.0, 0.0))
        sc.add_instance(Instance(sym.name, sym.name, "fondo", z=0.0, tx=tx, ty=ty))
    return sc.frame_program(0, 1)


def test_m2_deterministic_bytes():
    assert _program() == _program()


def test_m2_sky_is_a_gradient():
    pal = BG.palette()
    colors = {pal[f"sky{i:02d}"] for i in range(BG.SKY_BANDS)}
    assert BG.SKY_BANDS >= 24 and len(colors) >= 24


def test_m2_haze_is_a_soft_ramp():
    pal = BG.palette()
    for name, _, _, _, a0, a1, n in BG.HAZES:
        alphas = [int(pal[f"{name}{i:02d}"][7:9], 16) for i in range(n)]
        assert alphas[0] == 0, "top edge must be invisible (no hard line)"
        assert alphas == sorted(alphas) and alphas[-1] > 0
        assert max(b - a for a, b in zip(alphas, alphas[1:])) <= 0x10, "no visible step"


def test_m2_texture_present():
    syms = {s.name: s for s in BG.background_symbols()}
    tufts = [s for s in syms["colina"].shapes if s.id.startswith("t")]
    dots = [s for s in syms["sierra_cerca"].shapes if s.id.startswith("d")]
    faces = [s for s in syms["sierra_lejos"].shapes if s.id.startswith("sh")]
    assert len(tufts) >= 50 and len(dots) >= 50 and len(faces) >= 1


def test_m2_background_passes_core():
    run(_program())
