"""Pressure envelopes, stable material streams and accounting for the experimental pen."""

from math import hypot, isfinite
from random import Random
from collections import Counter
from contextlib import contextmanager
from control import MARKS, sha
from control import pen


def variation(key):
    return Random(int(sha(("ink19:v1:817:" + key).encode())[:16], 16))


def envelope(points, profile):
    """Bounded bisector offsets sampled by distance. No unbounded miter at a cusp."""
    p = []
    for x, y in points:
        if not isfinite(x) or not isfinite(y):
            raise ValueError("nonfinite")
        if not p or (x, y) != p[-1]:
            p.append((x, y))
    if len(p) < 2 or len(profile) < 2 or any(w < 0 or not isfinite(w) for w in profile):
        raise ValueError("degenerate")
    dist = [0.0]
    normals = []
    for (x, y), (u, v) in zip(p, p[1:]):
        d = hypot(u - x, v - y)
        dist.append(dist[-1] + d)
        normals.append(((y - v) / d, (u - x) / d))
    left, right = [], []
    for i, (x, y) in enumerate(p):
        pos = dist[i] / dist[-1] * (len(profile) - 1)
        k = min(int(pos), len(profile) - 2)
        width = profile[k] + (pos - k) * (profile[k + 1] - profile[k])
        if i == len(p) - 1:
            width = profile[-1]
        a, b = normals[max(0, i - 1)]
        u, v = normals[min(i, len(normals) - 1)]
        if p[0] == p[-1] and i in (0, len(p) - 1):
            a, b = normals[-1]
            u, v = normals[0]
        if a * u + b * v < -0.95:
            u, v = a, b
        r = 0.5 * width / hypot(a + u, b + v)
        dx, dy = r * (a + u), r * (b + v)
        left.append((x + dx, y + dy))
        right.append((x - dx, y - dy))
    return left + right[::-1]


def ink(col, points, weights=(0.1, 1.8, 0.02)):
    pen.path(col, [v for pair in envelope(points, weights) for v in pair])


def tuft(x, y, dx, dy, bend, w, col):
    pen.path(
        col,
        [
            x,
            y,
            "Q",
            x + dx * 0.42,
            y + dy * 0.42 + bend - w,
            x + dx,
            y + dy,
            "Q",
            x + dx * 0.33,
            y + dy * 0.33 + bend + w,
            x,
            y,
        ],
    )


def scratch(x, y, c="bcd8de"):
    pen.path(c, [x, y, x + 2, y - 1.2, x + 10, y - 3, x + 5, y - 0.7])


class Sheet:
    def __init__(self, level):
        self.level = level
        self.marks = {}
        self.ops = Counter(canvas=1)

    @contextmanager
    def family(self, name):
        a = len(pen.ops)
        yield
        self.ops[name] += len(pen.ops) - a

    def tag(self, name, anchor, draw, *args):
        start = len(pen.ops)
        pos = pen.point(*anchor)
        draw(*args)
        if start == len(pen.ops):
            raise ValueError(("culled witness", name, pos))
        i = next(
            i for i in range(start, len(pen.ops)) if pen.ops[i].startswith("MOVE ")
        )
        pen.ops.insert(i, "ID " + name)
        self.marks[name] = dict(local=anchor, xy=pos)

    def mark(self, name, draw, *args):
        self.tag(name, MARKS[name], draw, *MARKS[name], *args)
