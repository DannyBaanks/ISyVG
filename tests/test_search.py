"""Level 3 gates: G1 reproducible, G2 elitism (best never drops), G3 result
feasible and in bounds, G4 fail-closed arguments, G5 best builds a valid tree.
"""

from __future__ import annotations

import pytest

from isyvg import run
from isyvg.grammar import tree_symbol
from isyvg.sampler import TREE_SPACE, tree_feasible, tree_params
from isyvg.search import SearchError, evolve, score_params
from tests.test_grammar import _program


def test_g1_reproducible():
    a = evolve(12, 4, 3)
    b = evolve(12, 4, 3)
    assert a == b


def test_g2_best_is_non_decreasing():
    h = evolve(16, 6, 5)["history"]
    assert len(h) == 7
    assert all(b >= a - 1e-12 for a, b in zip(h, h[1:])), h


def test_g2_search_not_worse_than_initial_sample():
    res = evolve(16, 6, 9)
    assert res["score"] >= res["history"][0] - 1e-12


def test_g3_result_feasible_and_in_bounds():
    best = evolve(12, 4, 2)["best"]
    assert tree_feasible(best)
    for name, (kind, lo, hi) in TREE_SPACE.items():
        assert lo <= best[name] <= hi, name
        if kind == "int":
            assert float(best[name]).is_integer()


@pytest.mark.parametrize("kw", [
    dict(pop=3, gens=1, seed=1), dict(pop=201, gens=1, seed=1),
    dict(pop=8, gens=51, seed=1), dict(pop=8, gens=1, seed=1.5),
    dict(pop=8, gens=1, seed=1, elite=8), dict(pop=8, gens=1, seed=1, elite=0),
    dict(pop=True, gens=1, seed=1),
])
def test_g4_fail_closed(kw):
    with pytest.raises(SearchError):
        evolve(**kw)


def test_g4_empty_metric_penalized_not_crash():
    from isyvg.grammar import TreeParams
    assert score_params(TreeParams(depth=2, trunk=60.0)) > -1e8


def test_g5_best_builds_valid_tree():
    best = evolve(12, 3, 4)["best"]
    sym = tree_symbol("arbol", 1, tree_params(best))
    run(_program(sym))
