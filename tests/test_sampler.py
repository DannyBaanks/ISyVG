"""Level 2 gates: G1 reproducible, G2 LHS stratification, G3 constraints hold,
G4 fail-closed, G5 every sampled row builds a valid tree.
"""

from __future__ import annotations

import pytest

from isyvg import run
from isyvg.grammar import tree_symbol
from isyvg.sampler import (TREE_SPACE, SamplerError, sample, strata_hits,
                           tree_feasible, tree_params)
from tests.test_grammar import _program

FLOAT_SPACE = {"a": ("float", 0.0, 1.0), "b": ("float", -5.0, 5.0),
               "c": ("float", 10.0, 20.0)}


def test_g1_same_seed_same_rows_and_different_seed_differs():
    a = sample(FLOAT_SPACE, 16, 3)
    assert a == sample(FLOAT_SPACE, 16, 3)
    assert a != sample(FLOAT_SPACE, 16, 4)


@pytest.mark.parametrize("seed", [0, 1, 99])
def test_g2_lhs_hits_every_stratum(seed):
    n = 20
    rows = sample(FLOAT_SPACE, n, seed)
    assert len(rows) == n
    hits = strata_hits(rows, FLOAT_SPACE, n)
    assert all(v == n for v in hits.values()), hits


def test_g3_constraints_hold_and_count_is_exact():
    rows = sample(TREE_SPACE, 40, 7, constraints=[tree_feasible])
    assert len(rows) == 40
    assert all(tree_feasible(r) for r in rows)
    assert all(TREE_SPACE["depth"][1] <= r["depth"] <= TREE_SPACE["depth"][2] for r in rows)


def test_g4_infeasible_fails_closed():
    with pytest.raises(SamplerError):
        sample(TREE_SPACE, 10, 1, constraints=[lambda r: False])


@pytest.mark.parametrize("bad", [
    {}, {"x": ("float", 1.0, 0.0)}, {"x": ("int", 0.5, 2.0)},
    {"x": ("gauss", 0, 1)}, {"x": ("float", float("nan"), 1.0)},
])
def test_g4_bad_space_rejected(bad):
    with pytest.raises(SamplerError):
        sample(bad, 4, 1)


def test_g4_bad_n_and_seed():
    for n in (0, 10001, True, 2.5):
        with pytest.raises(SamplerError):
            sample(FLOAT_SPACE, n, 1)
    with pytest.raises(SamplerError):
        sample(FLOAT_SPACE, 4, 1.5)


def test_g5_every_row_builds_valid_tree():
    rows = sample(TREE_SPACE, 12, 5, constraints=[tree_feasible])
    for r in rows:
        sym = tree_symbol("arbol", 1, tree_params(r))
        run(_program(sym))
