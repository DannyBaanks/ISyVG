"""Grammar v0 gates: G1 reproducible, G2 measured variety, G3 valid ISyVG,
G4 fail-closed parameters, G5 bounded geometry. Pure Python, runs anywhere.
"""

from __future__ import annotations

import math

import pytest

from isyvg import run
from isyvg.grammar import GrammarError, TreeParams, tree_symbol
from isyvg.scene import Instance, Scene

PAL = {"clear": "#00000000", "trunk": "#4a2c2a", "blossom": "#ffb7d0",
       "sky": "#101030"}


def _fingerprint(sym) -> tuple:
    return tuple((s.id, s.start, tuple(s.segs), s.stroke, s.width) for s in sym.shapes)


def _program(sym) -> str:
    sc = Scene(1000, 1000, PAL["sky"], PAL)
    sc.add_symbol(sym)
    sc.add_instance(Instance("t", sym.name, "primer_plano", z=1.0, pivot=(0, 0),
                             tx=500, ty=990))
    return sc.frame_program(0, 1)


def test_g1_same_seed_same_symbol_and_text():
    a = tree_symbol("arbol", 7)
    b = tree_symbol("arbol", 7)
    assert _fingerprint(a) == _fingerprint(b)
    assert _program(a) == _program(b)


def test_g1_different_inputs_change_output():
    base = _fingerprint(tree_symbol("arbol", 7))
    assert _fingerprint(tree_symbol("arbol", 8)) != base
    assert _fingerprint(tree_symbol("arbol", "7")) != base  # str seed is its own stream


def test_g2_variety_across_seeds():
    syms = [tree_symbol("arbol", s) for s in range(20)]
    distinct = {_fingerprint(s) for s in syms}
    counts = {len(s.shapes) for s in syms}
    assert len(distinct) == 20
    assert len(counts) >= 3, counts


@pytest.mark.parametrize("seed", [0, 1, 2, 3, 42])
def test_g3_program_passes_core(seed):
    result = run(_program(tree_symbol("arbol", seed)))
    assert result is not None


BAD = [
    TreeParams(depth=-1),
    TreeParams(depth=8),
    TreeParams(depth=True),
    TreeParams(trunk=0),
    TreeParams(trunk=float("nan")),
    TreeParams(decay=1.0),
    TreeParams(decay=0),
    TreeParams(spread=(0.6, 0.2)),
    TreeParams(spread=(0.2, 2.0)),
    TreeParams(jitter=0.5),
    TreeParams(width=-1),
    TreeParams(leaf_size=0),
    TreeParams(stroke=""),
]


@pytest.mark.parametrize("p", BAD)
def test_g4_fail_closed(p):
    with pytest.raises(GrammarError):
        tree_symbol("arbol", 1, p)


def test_g4_bad_seed_type_rejected():
    with pytest.raises(GrammarError):
        tree_symbol("arbol", 1.5)


@pytest.mark.parametrize("seed", range(10))
def test_g5_bounded_and_finite(seed):
    p = TreeParams()
    sym = tree_symbol("arbol", seed, p)
    bound = p.trunk / (1 - p.decay) * (1 + p.jitter) + p.leaf_size
    for s in sym.shapes:
        pts = [s.start] + [(x, y) for seg in s.segs for x, y in [seg[-2:]]]
        for x, y in pts:
            assert math.isfinite(x) and math.isfinite(y)
            assert abs(x) <= bound and abs(y) <= bound


def test_g1_demo_scene_reproducible():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "grammar_demo", Path(__file__).resolve().parents[1] / "examples" / "grammar_demo.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    a = mod.build().frame_program(0, 1)
    b = mod.build().frame_program(0, 1)
    assert a == b
    run(a)
