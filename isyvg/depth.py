"""Real occlusion between convex polygons (painter order is not enough).

Input: iterable of ``(id, z, [(x, y), ...])``; larger z = closer.
Output: ``{id: [fragment, ...]}`` where each fragment is a list of (x, y)
rounded to 3 decimals (ROUND_HALF_EVEN); keys follow stable (z, id) order,
farthest first. A fully hidden polygon maps to ``[]``.

LIMITS (documented, enforced): only CONVEX simple polygons with non-zero
area are accepted; concave ones raise ValueError. Fails closed on non-finite
numbers, fewer than 3 points, duplicate ids and non-finite z. Equal z is
resolved by id (larger id is "closer"). Fragments of one polygon are disjoint
convex pieces, so their areas add up exactly to the visible area.
"""

from __future__ import annotations

import math
from decimal import ROUND_HALF_EVEN, Decimal

_EPS_AREA = 1e-12
_EPS_CONVEX = 1e-9
_Q = Decimal("0.001")


def _fin(v, what):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{what}: non-finite or non-numeric value {v!r}")
    return float(v)


def area(poly) -> float:
    s = 0.0
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        s += x1 * y2 - x2 * y1
    return s / 2.0


def _validate(pid, pts):
    try:
        pts = list(pts)
    except TypeError:
        raise ValueError(f"polygon {pid!r}: points not iterable") from None
    if len(pts) < 3:
        raise ValueError(f"polygon {pid!r}: needs at least 3 points")
    out = []
    for p in pts:
        try:
            x, y = p
        except (TypeError, ValueError):
            raise ValueError(f"polygon {pid!r}: bad point {p!r}") from None
        out.append((_fin(x, f"polygon {pid!r}"), _fin(y, f"polygon {pid!r}")))
    a = area(out)
    if abs(a) <= _EPS_AREA:
        raise ValueError(f"polygon {pid!r}: zero area")
    if a < 0:
        out.reverse()
    n = len(out)
    for i in range(n):
        (x1, y1), (x2, y2), (x3, y3) = out[i], out[(i + 1) % n], out[(i + 2) % n]
        if (x2 - x1) * (y3 - y2) - (y2 - y1) * (x3 - x2) < -_EPS_CONVEX:
            raise ValueError(f"polygon {pid!r}: not convex (unsupported)")
    return out  # CCW


def _clip(poly, a, b, inside):
    """Sutherland-Hodgman against the line a->b; keep left (inside) or right side."""
    ax, ay = a
    bx, by = b

    def f(p):
        v = (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)
        return v if inside else -v

    res = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        fp, fq = f(p), f(q)
        if fp >= 0:
            res.append(p)
        if (fp > 0 and fq < 0) or (fp < 0 and fq > 0):
            t = fp / (fp - fq)
            res.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    if len(res) < 3 or abs(area(res)) <= _EPS_AREA:
        return []
    return res


def _subtract(frags, clip):
    out = []
    n = len(clip)
    for frag in frags:
        rest = frag
        for i in range(n):
            a, b = clip[i], clip[(i + 1) % n]
            outside = _clip(rest, a, b, False)
            if outside:
                out.append(outside)
            rest = _clip(rest, a, b, True)
            if not rest:
                break
        # whatever remains in `rest` is inside clip: hidden
    return out


def _round(poly):
    return [
        (
            float(Decimal(repr(x)).quantize(_Q, rounding=ROUND_HALF_EVEN)) + 0.0,
            float(Decimal(repr(y)).quantize(_Q, rounding=ROUND_HALF_EVEN)) + 0.0,
        )
        for x, y in poly
    ]


def visible_fragments(polygons):
    items = []
    seen = set()
    for item in polygons:
        try:
            pid, z, pts = item
        except (TypeError, ValueError):
            raise ValueError(f"bad polygon entry {item!r}") from None
        if pid in seen:
            raise ValueError(f"duplicate id {pid!r}")
        seen.add(pid)
        items.append((_fin(z, f"polygon {pid!r} z"), pid, _validate(pid, pts)))
    try:
        items.sort(key=lambda t: (t[0], t[1]))
    except TypeError:
        raise ValueError("ids must be mutually comparable") from None
    result = {}
    for i, (z, pid, poly) in enumerate(items):
        frags = [poly]
        for _, _, over in items[i + 1:]:
            frags = _subtract(frags, over)
            if not frags:
                break
        result[pid] = [_round(f) for f in frags]
    return result
