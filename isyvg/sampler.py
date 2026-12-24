"""Level 2: seeded Latin-hypercube sampling over a declared parameter space.

A space maps name -> ("float", lo, hi) | ("int", lo, hi). Constraints are
predicates over one sample dict. Same (space, n, seed) gives the same rows.

Stratification guarantee: without constraints, each dimension of a batch of n
rows hits every one of its n strata exactly once. With constraints, rows are
drawn in whole LHS batches and only feasible rows are kept; the batch count
is capped, and if n feasible rows cannot be found the call raises (fail-closed).
"""

from __future__ import annotations

import math
import random
from typing import Callable, Iterable

Constraint = Callable[[dict], bool]
MAX_ROUNDS = 50


class SamplerError(ValueError):
    pass


def _check_space(space: dict) -> list[str]:
    if not isinstance(space, dict) or not space:
        raise SamplerError("space must be a non-empty dict")
    for name, spec in space.items():
        if not isinstance(name, str) or not name:
            raise SamplerError(f"bad name {name!r}")
        if not (isinstance(spec, tuple) and len(spec) == 3 and spec[0] in ("float", "int")):
            raise SamplerError(f"{name}: spec must be (kind, lo, hi)")
        kind, lo, hi = spec
        if isinstance(lo, bool) or isinstance(hi, bool):
            raise SamplerError(f"{name}: bounds must be numbers")
        if not (isinstance(lo, (int, float)) and isinstance(hi, (int, float))):
            raise SamplerError(f"{name}: bounds must be numbers")
        try:
            flo, fhi = float(lo), float(hi)
        except OverflowError:
            raise SamplerError(f"{name}: need finite lo <= hi") from None
        if not (math.isfinite(flo) and math.isfinite(fhi)) or flo > fhi:
            raise SamplerError(f"{name}: need finite lo <= hi")
        if kind == "int" and (not flo.is_integer() or not fhi.is_integer()):
            raise SamplerError(f"{name}: int bounds must be integers")
    return sorted(space)


def _lhs_batch(space: dict, names: list[str], n: int, rng: random.Random) -> list[dict]:
    cols = {}
    for name in names:  # fixed order: draw order is part of the determinism
        perm = rng.sample(range(n), n)
        kind, lo, hi = space[name]
        col = []
        for k in perm:
            u = (k + rng.random()) / n
            v = lo + (hi - lo) * u
            col.append(int(math.floor(v + 0.5)) if kind == "int" else float(v))
        if kind == "int":
            col = [min(max(c, int(lo)), int(hi)) for c in col]
        cols[name] = col
    return [{name: cols[name][i] for name in names} for i in range(n)]


def sample(space: dict, n: int, seed, constraints: Iterable[Constraint] = ()) -> list[dict]:
    """Return n feasible rows (dicts) from a seeded Latin hypercube."""
    names = _check_space(space)
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 10000:
        raise SamplerError("n must be an int in 1..10000")
    if isinstance(seed, bool) or not isinstance(seed, (int, str)):
        raise SamplerError("seed must be int or str")
    try:
        cons = list(constraints)
    except TypeError:
        raise SamplerError("constraints must be iterable") from None
    if not all(callable(c) for c in cons):
        raise SamplerError("constraints must be callable")
    rng = random.Random(f"{seed}|{n}|{'|'.join(names)}")
    out: list[dict] = []
    for _ in range(MAX_ROUNDS):
        for row in _lhs_batch(space, names, n, rng):
            if all(c(row) for c in cons):
                out.append(row)
                if len(out) == n:
                    return out
        if not cons:  # unconstrained: one batch is always enough
            return out
    raise SamplerError(f"only {len(out)} of {n} feasible rows after {MAX_ROUNDS} rounds")


def strata_hits(rows: list[dict], space: dict, n: int) -> dict[str, int]:
    """For each dimension, how many of the n strata are hit (n means full LHS)."""
    res = {}
    for name, (kind, lo, hi) in space.items():
        seen = set()
        for r in rows:
            u = (r[name] - lo) / (hi - lo) if hi > lo else 0.0
            seen.add(min(int(u * n), n - 1))
        res[name] = len(seen)
    return res


# --- binding to the tree grammar (level 1) -------------------------------

TREE_SPACE = {
    "depth": ("int", 2, 6),
    "trunk": ("float", 60.0, 130.0),
    "decay": ("float", 0.6, 0.8),
    "split": ("float", 0.5, 1.0),
    "spread_lo": ("float", 0.1, 0.5),
    "spread_hi": ("float", 0.3, 0.9),
}


def tree_feasible(row: dict) -> bool:
    return row["spread_lo"] <= row["spread_hi"]


def tree_params(row: dict):
    """Row -> TreeParams (validated by the grammar itself)."""
    from .grammar import TreeParams
    return TreeParams(depth=int(row["depth"]), trunk=float(row["trunk"]),
                      decay=float(row["decay"]), split=float(row["split"]),
                      spread=(float(row["spread_lo"]), float(row["spread_hi"])))
