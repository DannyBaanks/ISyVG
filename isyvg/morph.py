"""M0: morph between two closed poses with the same number of points.

`morph(a, b, u, easing)` lerps point-by-point with an easing curve from
isyvg.easing (u in [0,1]). Poses must match in length (correspondence by index).
`max_step` measures the largest per-point move between consecutive frames, and
`self_intersections` counts crossings of a closed loop (used as a gate).
Fail-closed: mismatched or non-finite inputs raise MorphError.
"""

from __future__ import annotations

import math

from .easing import ease


class MorphError(ValueError):
    pass


def _check_pose(pose, name: str) -> list[tuple[float, float]]:
    out = []
    for p in pose:
        if len(p) != 2:
            raise MorphError(f"{name}: point needs 2 coordinates")
        x, y = p
        for v in (x, y):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise MorphError(f"{name}: non-finite coordinate {p!r}")
        out.append((float(x), float(y)))
    if len(out) < 3:
        raise MorphError(f"{name}: need at least 3 points")
    return out


def morph(a, b, u: float, easing: str = "ease_in_out_cubic") -> list[tuple[float, float]]:
    pa = _check_pose(a, "a")
    pb = _check_pose(b, "b")
    if len(pa) != len(pb):
        raise MorphError(f"pose lengths differ: {len(pa)} vs {len(pb)}")
    s = ease(easing, u)
    return [(x0 + (x1 - x0) * s, y0 + (y1 - y0) * s) for (x0, y0), (x1, y1) in zip(pa, pb)]


def max_step(seq) -> float:
    """Largest per-point displacement between consecutive poses of a sequence."""
    worst = 0.0
    for p, q in zip(seq, seq[1:]):
        if len(p) != len(q):
            raise MorphError("sequence poses differ in length")
        for (x0, y0), (x1, y1) in zip(p, q):
            worst = max(worst, math.hypot(x1 - x0, y1 - y0))
    return worst


def _cross(o, a, b) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _seg_cross(p1, p2, p3, p4) -> bool:
    d1 = _cross(p3, p4, p1)
    d2 = _cross(p3, p4, p2)
    d3 = _cross(p1, p2, p3)
    d4 = _cross(p1, p2, p4)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 * d2 < 0 and d3 * d4 < 0


def self_intersections(loop) -> int:
    """Number of proper crossings between non-adjacent edges of a closed loop."""
    n = len(loop)
    if n < 4:
        return 0
    count = 0
    for i in range(n):
        a, b = loop[i], loop[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            c, d = loop[j], loop[(j + 1) % n]
            if _seg_cross(a, b, c, d):
                count += 1
    return count
