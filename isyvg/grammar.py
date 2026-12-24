"""Seeded branching grammar (nivel 1 de la escalera generativa determinista).

A symbol is expanded from axiom + rules. Every random draw comes from one
`random.Random(seed)` in a fixed order, so the same (seed, params) always gives
the same Symbol and the same ISyVG text. Different seeds give different
variety, which the tests measure. Nothing reads the clock or global random.

Grammar: a trunk segment `F` is replaced, up to `depth` times, by itself plus
two child branches rotated by +/- an angle drawn per node; lengths shrink by
`decay` per level. Leaves are short strokes at the tips.

Fail-closed: bad parameters raise GrammarError; nothing is returned.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .core import HEX_RE, NAME_RE
from .scene import Shape, Symbol, polyline_shape


class GrammarError(ValueError):
    pass


@dataclass(frozen=True)
class TreeParams:
    depth: int = 4                 # 0..7
    trunk: float = 90.0            # first segment length, > 0
    decay: float = 0.72            # length factor per level, 0 < d < 1
    spread: tuple[float, float] = (0.25, 0.6)   # branch half-angle range, radians
    jitter: float = 0.12           # per-node length jitter fraction, 0 <= j < 0.5
    split: float = 0.8             # chance a node forks in two (else one child), 0..1
    width: float = 6.0             # trunk stroke width, > 0
    stroke: str = "trunk"
    leaf: str = "blossom"
    leaf_size: float = 5.0         # > 0


def _num(name: str, v, lo: float, hi: float, lo_open: bool = False,
         hi_open: bool = False) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise GrammarError(f"{name} must be a number: {v!r}")
    try:
        f = float(v)
    except OverflowError:
        raise GrammarError(f"{name} not finite: {v!r}") from None
    if not math.isfinite(f):
        raise GrammarError(f"{name} not finite: {v!r}")
    if f < lo or f > hi or (lo_open and f == lo) or (hi_open and f == hi):
        raise GrammarError(f"{name} out of range: {v!r}")
    return f


def _check(p: TreeParams) -> None:
    if isinstance(p.depth, bool) or not isinstance(p.depth, int) or not 0 <= p.depth <= 7:
        raise GrammarError(f"depth must be int in 0..7: {p.depth!r}")
    _num("trunk", p.trunk, 0.0, 1e4, lo_open=True)
    _num("decay", p.decay, 0.0, 1.0, lo_open=True, hi_open=True)
    if not (isinstance(p.spread, tuple) and len(p.spread) == 2):
        raise GrammarError("spread must be a (lo, hi) pair")
    lo, hi = (_num("spread", v, 0.0, math.pi / 2) for v in p.spread)
    if lo > hi:
        raise GrammarError("spread lo must be <= hi")
    _num("jitter", p.jitter, 0.0, 0.5, hi_open=True)
    _num("split", p.split, 0.0, 1.0)
    _num("width", p.width, 0.0, 1e3, lo_open=True)
    _num("leaf_size", p.leaf_size, 0.0, 1e3, lo_open=True)
    for name in ("stroke", "leaf"):
        v = getattr(p, name)
        if not isinstance(v, str) or not (NAME_RE.match(v) or HEX_RE.match(v)) or v == "none":
            raise GrammarError(f"{name} must be a palette name or #rrggbb: {v!r}")


def tree_symbol(name: str, seed, p: TreeParams = TreeParams()) -> Symbol:
    """Expand the tree grammar into a Symbol rooted at (0, 0), growing up (-y)."""
    _check(p)
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise GrammarError(f"name must be a plain name: {name!r}")
    if isinstance(seed, bool) or not isinstance(seed, (int, str)):
        raise GrammarError(f"seed must be int or str: {seed!r}")
    rng = random.Random(seed)
    shapes: list[Shape] = []
    counter = [0]

    def sid(prefix: str) -> str:
        counter[0] += 1
        return f"{prefix}{counter[0]}"

    def grow(x: float, y: float, angle: float, length: float, level: int) -> None:
        # one draw per node, always in this order: jitter, then the two spreads
        j = 1.0 + p.jitter * (2 * rng.random() - 1)
        ln = length * j
        ex = x + ln * math.sin(angle)
        ey = y - ln * math.cos(angle)
        w = max(p.width * (p.decay ** level), 0.5)
        shapes.append(polyline_shape(sid("b"), [(x, y), (ex, ey)], close=False,
                                     stroke=p.stroke, width=round(w, 3)))
        if level >= p.depth:
            shapes.append(polyline_shape(sid("l"), [(ex - p.leaf_size / 2, ey),
                                                   (ex + p.leaf_size / 2, ey)],
                                         close=False, stroke=p.leaf, width=p.leaf_size))
            return
        lo, hi = p.spread
        # topology draw first, then one spread draw per child (fixed order)
        if rng.random() < p.split:
            for sign in (-1.0, 1.0):
                s = lo + (hi - lo) * rng.random()
                grow(ex, ey, angle + sign * s, ln * p.decay, level + 1)
        else:
            s = lo + (hi - lo) * rng.random()
            grow(ex, ey, angle + s * (1.0 if rng.random() < 0.5 else -1.0),
                 ln * p.decay, level + 1)

    grow(0.0, 0.0, 0.0, p.trunk, 0)
    return Symbol(name, shapes)
