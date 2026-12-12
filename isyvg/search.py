"""Level 3: seeded evolutionary search guided by a deterministic metric.

Metric: rasterize the tree's ink onto a fixed grid (no clock, no float
accumulation order issues: integer cell sets). Score rewards ink coverage near
TARGET_COVERAGE and penalizes left/right imbalance around the trunk.

Search: population from the level-2 sampler; each generation keeps the top
`elite` rows (ties broken by row index), then fills the rest with mutants from
one seeded Random. Elitism makes the best score non-decreasing.

Fail-closed: bad arguments raise SearchError; infeasible children are
discarded (the parent is kept instead), never silently repaired.
"""

from __future__ import annotations

import math
import random

from .grammar import TreeParams, tree_symbol
from .sampler import TREE_SPACE, SamplerError, sample, tree_feasible, tree_params

CELL = 6.0                 # raster cell size, tree units
EXTENT = 260.0             # half-width of the raster window
TARGET_COVERAGE = 0.12     # occupied cells / cells in the window's active box
BALANCE_W = 0.5


class SearchError(ValueError):
    pass


def _cells(sym) -> set[tuple[int, int]]:
    occ = set()
    for shape in sym.shapes:
        pts = [shape.start] + [tuple(seg[-2:]) for seg in shape.segs]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            steps = max(1, int(math.hypot(x1 - x0, y1 - y0) / (CELL / 2)))
            for k in range(steps + 1):
                t = k / steps
                x = x0 + (x1 - x0) * t
                y = y0 + (y1 - y0) * t
                occ.add((int(math.floor(x / CELL)), int(math.floor(y / CELL))))
    return occ


def score_params(p: TreeParams) -> float:
    """Deterministic score of one grammar setting (higher is better)."""
    occ = _cells(tree_symbol("m", 1, p))
    if not occ:
        return -1e9
    xs = [c[0] for c in occ]
    ys = [c[1] for c in occ]
    box = (max(xs) - min(xs) + 1) * (max(ys) - min(ys) + 1)
    coverage = len(occ) / box
    left = sum(1 for cx, _ in occ if cx * CELL < 0)
    right = sum(1 for cx, _ in occ if cx * CELL >= 0)
    balance = abs(left - right) / len(occ)
    return -abs(coverage - TARGET_COVERAGE) - BALANCE_W * balance


def _score_row(row: dict) -> float:
    return score_params(tree_params(row))


def _mutate(row: dict, rng: random.Random) -> dict:
    child = dict(row)
    for name, (kind, lo, hi) in TREE_SPACE.items():
        if rng.random() < 0.5:
            step = (hi - lo) * 0.1 * (2 * rng.random() - 1)
            v = child[name] + step
            v = min(max(v, lo), hi)
            child[name] = int(round(v)) if kind == "int" else float(v)
    return child


def evolve(pop: int, gens: int, seed, elite: int = 4) -> dict:
    """Run the search. Returns best row, its score, and per-generation best history."""
    if isinstance(pop, bool) or not isinstance(pop, int) or not 4 <= pop <= 200:
        raise SearchError("pop must be an int in 4..200")
    if isinstance(gens, bool) or not isinstance(gens, int) or not 0 <= gens <= 50:
        raise SearchError("gens must be an int in 0..50")
    if isinstance(elite, bool) or not isinstance(elite, int) or not 1 <= elite < pop:
        raise SearchError("elite must be an int in 1..pop-1")
    if isinstance(seed, bool) or not isinstance(seed, (int, str)):
        raise SearchError("seed must be int or str")
    try:
        rows = sample(TREE_SPACE, pop, seed, constraints=[tree_feasible])
    except SamplerError as e:
        raise SearchError(str(e)) from None
    rng = random.Random(f"search|{seed}|{pop}|{gens}")
    history = []
    for g in range(gens + 1):
        scored = sorted(((_score_row(r), i, r) for i, r in enumerate(rows)),
                        key=lambda t: (-t[0], t[1]))
        history.append(scored[0][0])
        if g == gens:
            break
        parents = [r for _, _, r in scored[:elite]]
        nxt = list(parents)
        while len(nxt) < pop:
            parent = parents[rng.randrange(len(parents))]
            child = None
            for _ in range(20):
                cand = _mutate(parent, rng)
                if tree_feasible(cand):
                    child = cand
                    break
            nxt.append(child if child is not None else parent)
        rows = nxt
    best_score, _, best_row = scored[0]
    return {"best": best_row, "score": best_score, "history": history}
