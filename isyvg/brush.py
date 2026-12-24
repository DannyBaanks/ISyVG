"""Deterministic brushes that emit plain ISyVG text (no SAVE, no clock, no luck).

Every number goes through `fmt` rules of core.py: Decimal, 0.001, ROUND_HALF_EVEN.
Fail-closed: bad input raises ValueError and nothing is returned.
"""

from __future__ import annotations

import math
import random
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation

Q = Decimal("0.001")
MAX_N = 2000


def _num(v: float) -> str:
    """Same text as core.fmt for a float (via its exact Decimal)."""
    _finite(v)
    try:
        s = format(Decimal(repr(float(v))).quantize(Q, rounding=ROUND_HALF_EVEN), "f")
    except (InvalidOperation, ValueError, OverflowError):
        raise ValueError(f"not a finite coordinate: {v!r}") from None
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _finite(*vals) -> None:
    for v in vals:
        if isinstance(v, bool) or not isinstance(v, (int, float, Decimal)):
            raise ValueError(f"not a number: {v!r}")
        try:
            ok = math.isfinite(float(v))
        except (OverflowError, ValueError):
            ok = False
        if not ok:
            raise ValueError(f"not finite: {v!r}")


def _points(points) -> list[tuple[float, float]]:
    if isinstance(points, (str, bytes)) or not hasattr(points, "__iter__"):
        raise ValueError(f"points must be an iterable of pairs: {points!r}")
    pts = []
    for p in points:
        if isinstance(p, (str, bytes, dict)) or not hasattr(p, "__len__") or len(p) != 2:
            raise ValueError(f"point needs 2 coordinates: {p!r}")
        _finite(p[0], p[1])
        pts.append((float(p[0]), float(p[1])))
    if len(pts) < 2:
        raise ValueError("need at least 2 points")
    return pts


def taper_stroke(points, w0, w1) -> list[str]:
    """Closed polygon of a stroke whose width goes w0 -> w1 along the polyline.

    Left side forward, right side backward, CLOSE. Width is interpolated by
    arc length; at each vertex the offset follows the averaged normal.
    """
    _finite(w0, w1)
    w0, w1 = float(w0), float(w1)
    if w0 <= 0 or w1 <= 0:
        raise ValueError("widths must be > 0")
    pts = _points(points)
    segs = []
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        d = math.hypot(bx - ax, by - ay)
        if d > 0:
            segs.append(((bx - ax) / d, (by - ay) / d, d))
    if not segs:
        raise ValueError("degenerate polyline (zero length)")
    total = sum(s[2] for s in segs)
    # cumulative arc length per vertex
    cum = [0.0]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.hypot(bx - ax, by - ay))
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        dirs = []
        if i > 0:
            dx, dy = x - pts[i - 1][0], y - pts[i - 1][1]
            d = math.hypot(dx, dy)
            if d > 0:
                dirs.append((dx / d, dy / d))
        if i < len(pts) - 1:
            dx, dy = pts[i + 1][0] - x, pts[i + 1][1] - y
            d = math.hypot(dx, dy)
            if d > 0:
                dirs.append((dx / d, dy / d))
        if not dirs:  # repeated point inside a zero-length run: reuse first segment
            dirs.append((segs[0][0], segs[0][1]))
        tx = sum(d[0] for d in dirs)
        ty = sum(d[1] for d in dirs)
        n = math.hypot(tx, ty)
        if n < 1e-12:  # 180-degree reversal: fall back to the incoming direction
            tx, ty = dirs[0]
            n = 1.0
        tx, ty = tx / n, ty / n
        half = (w0 + (w1 - w0) * (cum[i] / total)) / 2
        left.append((x - ty * half, y + tx * half))
        right.append((x + ty * half, y - tx * half))
    poly = left + right[::-1]
    out = ["PEN up", f"MOVE {_num(poly[0][0])} {_num(poly[0][1])}"]
    out += [f"LINE {_num(x)} {_num(y)}" for x, y in poly[1:]]
    out.append("CLOSE")
    return out


def dispersion(center, n, radius, seed) -> list[tuple[str, str]]:
    """n points scattered uniformly in a disc; same seed => same points.

    Returns (x, y) as ISyVG number strings (0.001, half-even).
    """
    if isinstance(center, (str, bytes, dict)) or not hasattr(center, "__len__") or len(center) != 2:
        raise ValueError("center needs 2 coordinates")
    _finite(center[0], center[1], radius)
    if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= MAX_N:
        raise ValueError(f"n must be an int in 0..{MAX_N}")
    if float(radius) <= 0:
        raise ValueError("radius must be > 0")
    if isinstance(seed, bool) or not isinstance(seed, (int, str)):
        raise ValueError("seed must be int or str")
    rng = random.Random(seed)
    cx, cy, r = float(center[0]), float(center[1]), float(radius)
    pts = []
    for _ in range(n):
        a = rng.random() * 2 * math.pi
        d = r * math.sqrt(rng.random())
        pts.append((_num(cx + d * math.cos(a)), _num(cy + d * math.sin(a))))
    return pts


def dispersion_lines(center, n, radius, seed, size=1) -> list[str]:
    """Scatter as tiny closed squares (side `size`), as ISyVG lines."""
    _finite(size)
    if float(size) <= 0:
        raise ValueError("size must be > 0")
    h = float(size) / 2
    out = []
    for xs, ys in dispersion(center, n, radius, seed):
        x, y = float(xs), float(ys)
        out += ["PEN up", f"MOVE {_num(x - h)} {_num(y - h)}",
                f"LINE {_num(x + h)} {_num(y - h)}",
                f"LINE {_num(x + h)} {_num(y + h)}",
                f"LINE {_num(x - h)} {_num(y + h)}", "CLOSE"]
    return out
