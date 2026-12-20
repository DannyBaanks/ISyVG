"""A moving 1280 x 720 camera inside the ISyVG drawing area."""

import re
from contextlib import contextmanager
from math import cos, radians, sin

INK = "0b0b1b"
WHITE = "fffae6"
RED = "ff3231"
ICE = "7affff"
TOKEN = re.compile(r"[QC]|-?\d+\.?\d*")
OFFSET = (3456, 3736)


def start(bg):
    global ops, matrix, style
    ops = ["CANVAS 8192 8192 #" + bg]
    matrix = (1, 0, 0, 1, 0, 0)
    style = [None] * 3


def program():
    return "\n".join(ops) + "\n"


def point(x, y):
    a, b, c, d, e, f = matrix
    return (a * x + c * y + e, b * x + d * y + f)


@contextmanager
def at(x=0, y=0, s=1, r=0, sy=None):
    global matrix
    old = matrix
    a, b, c, d, e, f = old
    u, v = cos(radians(r)), sin(radians(r))
    h = s if sy is None else sy
    matrix = (
        (a * u + c * v) * s,
        (b * u + d * v) * s,
        (c * u - a * v) * h,
        (d * u - b * v) * h,
        *point(x, y),
    )
    try:
        yield
    finally:
        matrix = old


def path(fill, data, stroke=None, width=2):
    items = TOKEN.findall(data) if isinstance(data, str) else data
    pts, commands = [], []
    i = 0
    while i < len(items):
        k = items[i]
        n = 2
        if k in ("Q", "C"):
            n = 4 if k == "Q" else 6
            i += 1
        else:
            k = "L" if i else "M"
        commands.append((k, n // 2))
        for j in range(i, i + n, 2):
            pts.append(point(float(items[j]), float(items[j + 1])))
        i += n
    x, y = zip(*pts)
    a, b, c, d, _, _ = matrix
    w = max(0.1, width * abs(a * d - b * c) ** 0.5)
    if min(x) > 1280 + w or max(x) < -w or min(y) > 720 + w or max(y) < -w:
        return
    for j, (key, val) in enumerate(
        (
            ("FILL", "#" + fill if fill else "none"),
            ("COLOR", "#" + (stroke or "00000000")),
            ("WIDTH", f"{w:.2f}" if stroke else "1"),
        )
    ):
        if style[j] != val:
            ops.append(key + " " + val)
            style[j] = val
    i = 0
    for k, n in commands:
        args = " ".join(
            f"{max(0, min(8192, u + 3456)):.2f} {max(0, min(8192, v + 3736)):.2f}"
            for u, v in pts[i : i + n]
        )
        ops.append(
            {"M": "MOVE", "L": "LINE", "Q": "QUAD", "C": "CURVE"}[k] + " " + args
        )
        i += n
    if fill:
        ops.append("CLOSE")
    ops.append("PEN up")


def line(c, w, data):
    path(None, data, c, w)


def box(c, x, y, w, h):
    path(c, [x, y, x + w, y, x + w, y + h, x, y + h])


def oval(col, x, y, a, b=None, edge=None, w=2):
    if b is None:
        b = a
    u, v = a * 0.5523, b * 0.5523
    path(
        col,
        [
            x + a,
            y,
            "C",
            x + a,
            y + v,
            x + u,
            y + b,
            x,
            y + b,
            "C",
            x - u,
            y + b,
            x - a,
            y + v,
            x - a,
            y,
            "C",
            x - a,
            y - v,
            x - u,
            y - b,
            x,
            y - b,
            "C",
            x + u,
            y - b,
            x + a,
            y - v,
            x + a,
            y,
        ],
        edge,
        w,
    )


def alpha(c, x):
    return c + ("%02x" % round(255 * max(0, min(1, x))))
