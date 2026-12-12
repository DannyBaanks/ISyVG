"""Camera-frame clipping for scenes (so a shot can crop, e.g. a medium close-up).

The core fails closed on any point outside the canvas, which is right for hand
written programs but makes cropping impossible. This module clips geometry to
[0,W] x [0,H] BEFORE it reaches the core:

- curves are flattened (quadratic: 8 samples, cubic: 12 samples)
- closed shapes: Sutherland-Hodgman against the 4 canvas half-planes (the clip
  window is convex, so concave subjects are fine; they may gain zero-width
  bridges along the border, which are invisible)
- open strokes: Liang-Barsky per segment; one stroke may split into several pieces

Pure functions, deterministic, no clock, no randomness.
"""

from __future__ import annotations

Point = tuple[float, float]
QUAD_SAMPLES = 8
CUBIC_SAMPLES = 12


def flatten(start: Point, segs: list[tuple]) -> list[Point]:
    """Transformed path -> polyline. segs: ("LINE",x,y) | ("QUAD",x1,y1,x,y) | ("CURVE",6)."""
    pts = [start]
    cx, cy = start
    for seg in segs:
        kind, *v = seg
        if kind == "LINE":
            cx, cy = v
            pts.append((cx, cy))
        elif kind == "QUAD":
            x1, y1, x, y = v
            for k in range(1, QUAD_SAMPLES + 1):
                t = k / QUAD_SAMPLES
                a, b, c = (1 - t) ** 2, 2 * (1 - t) * t, t * t
                pts.append((a * cx + b * x1 + c * x, a * cy + b * y1 + c * y))
            cx, cy = x, y
        elif kind == "CURVE":
            x1, y1, x2, y2, x, y = v
            for k in range(1, CUBIC_SAMPLES + 1):
                t = k / CUBIC_SAMPLES
                a, b = (1 - t) ** 3, 3 * (1 - t) ** 2 * t
                c, d = 3 * (1 - t) * t * t, t ** 3
                pts.append((a * cx + b * x1 + c * x2 + d * x, a * cy + b * y1 + c * y2 + d * y))
            cx, cy = x, y
        else:
            raise ValueError(f"unknown segment kind {kind!r}")
    return pts


def inside_all(pts: list[Point], w: float, h: float) -> bool:
    return all(0.0 <= x <= w and 0.0 <= y <= h for x, y in pts)


def _clamp(p: Point, w: float, h: float) -> Point:
    return (min(max(p[0], 0.0), w), min(max(p[1], 0.0), h))


def clip_polygon(pts: list[Point], w: float, h: float) -> list[Point]:
    """Sutherland-Hodgman against the canvas. Returns [] if nothing is visible."""
    edges = [
        (lambda p: p[0] >= 0.0, lambda p, q: _cut_x(p, q, 0.0)),
        (lambda p: p[0] <= w, lambda p, q: _cut_x(p, q, w)),
        (lambda p: p[1] >= 0.0, lambda p, q: _cut_y(p, q, 0.0)),
        (lambda p: p[1] <= h, lambda p, q: _cut_y(p, q, h)),
    ]
    out = list(pts)
    for inside, cut in edges:
        if not out:
            return []
        src, out = out, []
        for i, q in enumerate(src):
            p = src[i - 1]
            if inside(q):
                if not inside(p):
                    out.append(cut(p, q))
                out.append(q)
            elif inside(p):
                out.append(cut(p, q))
    out = [_clamp(p, w, h) for p in out]
    return out if len(out) >= 3 else []


def _cut_x(p: Point, q: Point, x: float) -> Point:
    t = (x - p[0]) / (q[0] - p[0])
    return (x, p[1] + (q[1] - p[1]) * t)


def _cut_y(p: Point, q: Point, y: float) -> Point:
    t = (y - p[1]) / (q[1] - p[1])
    return (p[0] + (q[0] - p[0]) * t, y)


def _liang_barsky(p: Point, q: Point, w: float, h: float):
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, p[0]), (dx, w - p[0]), (-dy, p[1]), (dy, h - p[1])):
        if pk == 0:
            if qk < 0:
                return None
        else:
            r = qk / pk
            if pk < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
            if t0 > t1:
                return None
    a = (p[0] + dx * t0, p[1] + dy * t0)
    b = (p[0] + dx * t1, p[1] + dy * t1)
    return _clamp(a, w, h), _clamp(b, w, h)


def clip_polyline(pts: list[Point], w: float, h: float) -> list[list[Point]]:
    """Liang-Barsky per segment; consecutive visible segments are joined."""
    pieces: list[list[Point]] = []
    cur: list[Point] = []
    for p, q in zip(pts, pts[1:]):
        seg = _liang_barsky(p, q, w, h)
        if seg is None:
            if len(cur) >= 2:
                pieces.append(cur)
            cur = []
            continue
        a, b = seg
        if cur and cur[-1] == a:
            cur.append(b)
        else:
            if len(cur) >= 2:
                pieces.append(cur)
            cur = [a, b]
    if len(cur) >= 2:
        pieces.append(cur)
    return pieces
