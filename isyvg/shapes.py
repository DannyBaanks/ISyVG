"""M0: organic closed shapes from control points (Catmull-Rom, deterministic).

A pose is a closed list of (x, y) control points. `catmull_rom_closed` samples a
smooth loop through them; `pose_shape` turns the samples into an ISyVG Shape.
Fail-closed: non-finite or too few points raise ShapeError.
"""

from __future__ import annotations

import math

from .scene import Shape, polyline_shape


class ShapeError(ValueError):
    pass


def _points(pts) -> list[tuple[float, float]]:
    out = []
    for p in pts:
        if len(p) != 2:
            raise ShapeError(f"point needs 2 coordinates: {p!r}")
        x, y = p
        for v in (x, y):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ShapeError(f"non-finite coordinate: {p!r}")
        out.append((float(x), float(y)))
    if len(out) < 3:
        raise ShapeError("need at least 3 control points")
    return out


def catmull_rom_closed(pts, samples: int = 8) -> list[tuple[float, float]]:
    """Closed centripetal-free uniform Catmull-Rom loop, `samples` points per span."""
    if isinstance(samples, bool) or not isinstance(samples, int) or not 1 <= samples <= 64:
        raise ShapeError("samples must be an int in 1..64")
    p = _points(pts)
    n = len(p)
    out: list[tuple[float, float]] = []
    for i in range(n):
        p0, p1, p2, p3 = p[(i - 1) % n], p[i], p[(i + 1) % n], p[(i + 2) % n]
        for k in range(samples):
            t = k / samples
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                       + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                       + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                       + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                       + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    return out


def pose_shape(sid: str, pts, samples: int = 8, **style) -> Shape:
    """Organic closed Shape (stroke/fill via **style, same as polyline_shape)."""
    loop = catmull_rom_closed(pts, samples)
    return polyline_shape(sid, loop, close=True, **style)
