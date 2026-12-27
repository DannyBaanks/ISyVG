"""Meshes for every piece, in metres, standing on z = 0 and facing -y.

The same geometry feeds the review (coarse) and the picture (fine), so what
the review measures is what the picture shows. Every edge is rounded: a
perfectly sharp corner catches no light and gives a render away.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import cos, hypot, pi, sin

import numpy as np


@dataclass
class Parte:
    verts: np.ndarray            # (n, 3)
    caras: np.ndarray            # (m, 4); a triangle repeats its last vertex
    papel: str = "cuerpo"        # "cuerpo" takes the agent's material
    uv: np.ndarray | None = None # per vertex, only where a drawing goes
    color: np.ndarray | None = None   # per vertex, linear rgb, only for skins


def _soft(pts, r, steps):
    """Round the inner corners of an open (radius, z) profile."""
    out = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        rr = b[2] if len(b) > 2 else r
        p, q = (a[0] - b[0], a[1] - b[1]), (c[0] - b[0], c[1] - b[1])
        lp, lq = hypot(*p), hypot(*q)
        k = min(rr, lp * 0.49, lq * 0.49)
        s = (b[0] + p[0] / lp * k, b[1] + p[1] / lp * k)
        e = (b[0] + q[0] / lq * k, b[1] + q[1] / lq * k)
        for i in range(steps + 1):
            t = i / steps
            out.append(tuple((1 - t) ** 2 * s[j] + 2 * t * (1 - t) * b[j] + t * t * e[j] for j in (0, 1)))
    return [*out, pts[-1]]


def _dense(pts, most):
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        n = max(1, int(np.ceil(hypot(b[0] - a[0], b[1] - a[1]) / most)))
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n + 1)]
    return out


def torno(profile, fino, r=0.002, papel="cuerpo"):
    """Turn a (radius, z) profile around z, like clay on a wheel."""
    n = 128 if fino else 28
    pts = _soft(profile, r, 6 if fino else 1)
    if fino:
        pts = _dense(pts, 0.004)
    pts = [p for i, p in enumerate(pts) if i == 0 or hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) > 1e-7]
    a = np.arange(n) * 2 * pi / n
    ring = np.stack([np.cos(a), np.sin(a)], 1)
    verts = np.concatenate([np.concatenate([ring * max(p[0], 1e-5), np.full((n, 1), p[1])], 1) for p in pts])
    i, j = np.meshgrid(np.arange(len(pts) - 1), np.arange(n), indexing="ij")
    i, j, k = i.ravel(), j.ravel(), ((j + 1) % n).ravel()
    return Parte(verts, np.stack([i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j], 1), papel)


def bloque(w, d, h, r, fino, at=(0, 0, 0), papel="cuerpo"):
    """Box with rounded edges, base centred on `at`."""
    half = np.array([w, d, h]) / 2
    r = min(r, *(half * 0.95))
    steps = 6 if fino else 2
    verts, caras, base = [], [], 0
    for ax in range(3):
        u, v = (ax + 1) % 3, (ax + 2) % 3
        cu, cv = (np.concatenate([np.linspace(-half[q], -half[q] + r, steps), np.linspace(half[q] - r, half[q], steps)]) for q in (u, v))
        gu, gv = np.meshgrid(cu, cv, indexing="ij")
        n, m = gu.shape
        for side in (-1, 1):
            p = np.zeros((n * m, 3))
            p[:, ax], p[:, u], p[:, v] = side * half[ax], gu.ravel(), gv.ravel()
            q = np.clip(p, -(half - r), half - r)
            away = p - q
            verts.append(q + r * away / np.linalg.norm(away, axis=1, keepdims=True))
            i, j = (g.ravel() for g in np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij"))
            f = np.stack([i * m + j, (i + 1) * m + j, (i + 1) * m + j + 1, i * m + j + 1], 1) + base
            caras.append(f if side > 0 else f[:, ::-1])
            base += n * m
    return Parte(np.concatenate(verts) + np.array([0, 0, h / 2]) + np.array(at), np.concatenate(caras), papel)


def tubo(path, ra, rb, fino, papel="cuerpo"):
    """Sweep an ellipse (ra across, rb along y) along a path in the x-z plane."""
    n = 28 if fino else 8
    path = np.array(path, float)
    tan = np.gradient(path, axis=0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    a = np.arange(n) * 2 * pi / n
    verts = np.concatenate([
        np.stack([p[0] - t[1] * ra * np.cos(a), rb * np.sin(a), p[1] + t[0] * ra * np.cos(a)], 1)
        for p, t in zip(path, tan)])
    i, j = (g.ravel() for g in np.meshgrid(np.arange(len(path) - 1), np.arange(n), indexing="ij"))
    k = (j + 1) % n
    return Parte(verts, np.stack([i * n + j, (i + 1) * n + j, (i + 1) * n + k, i * n + k], 1), papel)


def _disc(r, z, fino, papel):
    # A liquid climbs a little where it touches the wall.
    return torno([(0, z), (r * 0.9, z), (r * 1.004, z + 0.0012)], fino, 0.002, papel)


def _taza(h, f, lleno):
    r, w = h * 0.455, h * 0.036
    body = torno([(0, 0.0015), (r * 0.62, 0.0015), (r * 0.64, 0), (r * 0.72, 0), (r * 0.93, h * 0.13, h * 0.13), (r, h),
                  (r - w, h), (r * 0.93 - w, h * 0.17, h * 0.13), (0, h * 0.075)], f, w * 0.48)
    t = np.linspace(-0.5, 0.5, 40 if f else 9) * pi
    x = r * 0.955 + np.cos(t) ** 0.8 * h * 0.33
    z = h * 0.53 + np.sin(t) * h * 0.29
    x[0], x[-1] = r * 0.93, r * 0.95
    out = [body, tubo(np.stack([x, z], 1), h * 0.042, h * 0.066, f)]
    if lleno:
        out.append(_disc((r - w) * 0.985, h * 0.83, f, lleno))
    return out


def _vaso(h, f, lleno):
    r, w = h * 0.31, 0.0022
    b = r * 0.86
    out = [torno([(0, 0), (b, 0), (r, h), (r - w, h), (b - w, h * 0.085), (0, h * 0.075)], f, 0.001)]
    if lleno:
        z = h * 0.66
        inner = lambda q: b - w + (r - b) * (q - h * 0.085) / (h * 0.915)
        out.append(torno([(0, h * 0.0752), (inner(h * 0.09) + 0.0002, h * 0.0855), (inner(z) + 0.0002, z), (0, z)], f, 0.0008, lleno))
    return out


def _botella(h, f, lleno):
    r, w = h * 0.135, 0.0028
    n = r * 0.36
    out = [torno([(0, 0.006), (r * 0.7, 0.002), (r, 0, 0.006), (r, h * 0.56, h * 0.09), (n * 1.05, h * 0.74, h * 0.06), (n, h * 0.95),
                  (n * 1.25, h * 0.955), (n * 1.25, h), (n - w * 0.7, h), (n - w * 0.7, h * 0.74, h * 0.06), (r - w, h * 0.555, h * 0.09),
                  (r - w, 0.006), (0, 0.011)], f, 0.0016)]
    if lleno:
        z = h * 0.5
        out.append(torno([(0, 0.0112), (r - w + 0.0002, 0.0065), (r - w + 0.0002, z), (0, z)], f, 0.001, lleno))
    return out


def _cuenco(h, f, lleno):
    r, w = h * 1.05, h * 0.055
    out = [torno([(0, 0.002), (r * 0.4, 0.002), (r * 0.42, 0), (r * 0.5, 0), (r * 0.9, h * 0.33, h * 0.4), (r, h), (r - w, h),
                  (r * 0.88 - w, h * 0.38, h * 0.4), (r * 0.45, h * 0.12, h * 0.1), (0, h * 0.09)], f, w * 0.45)]
    if lleno:
        out.append(_disc(r * 0.925 - w * 0.6, h * 0.72, f, lleno))
    return out


def _plato(h, f, _):
    r, w = max(0.095, h * 5.2), 0.0042
    return [torno([(0, 0.001), (r * 0.55, 0.001), (r * 0.56, 0), (r * 0.62, 0), (r * 0.68, h * 0.35, 0.01), (r, h - w * 0.4), (r, h),
                   (r * 0.68, h * 0.35 + w, 0.012), (r * 0.6, w * 1.2, 0.01), (0, w * 1.2)], f, w * 0.4)]


def _libro(h, f, _):
    w, d, c = 0.148, 0.212, 0.0026
    lomo = bloque(c * 1.4, d, h, c * 0.65, f, (-w / 2 + c * 0.7, 0, 0))
    return [bloque(w, d, c, c * 0.45, f), bloque(w, d, c, c * 0.45, f, (0, 0, h - c)), lomo,
            bloque(w - 0.007, d - 0.008, h - c * 2 + 0.0002, 0.0004, f, (0.0005, 0, c - 0.0001), "hojas")]


def _vela(h, f, _):
    r = min(0.034, max(0.011, h * 0.3))
    a = np.linspace(0, 1, 12)
    mecha = tubo(np.stack([0.0018 * a ** 2, h - 0.004 + 0.014 * a], 1), 0.0008, 0.0008, f, "mecha")
    flama = torno([(0, h + 0.006), (0.0032, h + 0.0095, 0.004), (0.0046, h + 0.016, 0.006), (0.0024, h + 0.027, 0.008), (0, h + 0.038)], f, 0.004, "flama")
    return [torno([(0, 0), (r, 0), (r, h), (r * 0.82, h - 0.0015), (r * 0.5, h - 0.004), (0, h - 0.004)], f, 0.0018), mecha, flama]


def _naranja(h, f, _):
    n = 90 if f else 14
    t = np.linspace(-pi / 2, pi / 2, n)
    R = h / 2
    pts = [(R * 1.03 * cos(a), R + R * sin(a) * (1 - 0.055 * abs(sin(a)) ** 9)) for a in t]
    body = torno([(0, pts[0][1]), *pts[1:-1], (0, pts[-1][1])], f, 0.0001, "naranja")
    top = pts[-1][1]
    return [body, torno([(0, top - 0.0008), (0.0034, top - 0.0004), (0.0028, top + 0.001), (0, top + 0.0012)], f, 0.0006, "rabito")]


def _cuadro(h, f, _):
    w, m, g = h * 0.8, max(0.012, h * 0.07), 0.02
    lean = 0.13
    parts = [bloque(w, g, m, 0.0015, f), bloque(w, g, m, 0.0015, f, (0, 0, h - m)),
             bloque(m, g, h - 2 * m + 0.0002, 0.0015, f, (-(w - m) / 2, 0, m)), bloque(m, g, h - 2 * m + 0.0002, 0.0015, f, ((w - m) / 2, 0, m))]
    a, b, y = w / 2 - m + 0.001, h - m + 0.001, -0.002
    parts.append(Parte(np.array([[-a, y, m - 0.001], [a, y, m - 0.001], [a, y, b], [-a, y, b]]), np.array([[0, 1, 2, 3]]), "lamina",
                       np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]])))
    for p in parts:
        y, z = p.verts[:, 1].copy(), p.verts[:, 2].copy()
        p.verts[:, 1], p.verts[:, 2] = y * cos(lean) + z * sin(lean), z * cos(lean) - y * sin(lean)
    low = min(p.verts[:, 2].min() for p in parts)
    for p in parts:
        p.verts[:, 2] -= low
    return parts


def _esfera(h, f, _):
    n = 72 if f else 12
    R = h / 2
    pts = [(R * cos(a), R + R * sin(a)) for a in np.linspace(-pi / 2, pi / 2, n)]
    return [torno([(0, 0), *pts[1:-1], (0, h)], f, 0.0001)]


def _gato(h, f, _):
    from .animal import envoltura
    v, c = envoltura("gato", bool(f))
    return [Parte(v * h / 32, c)]


HACER = {
    "gato": _gato,
    "taza": _taza, "vaso": _vaso, "botella": _botella, "cuenco": _cuenco, "plato": _plato, "libro": _libro,
    "vela": _vela, "naranja": _naranja, "cuadro": _cuadro, "esfera": _esfera,
    "caja": lambda h, f, _: [bloque(h, h, h, min(0.004, h * 0.06), f)],
    "cilindro": lambda h, f, _: [torno([(0, 0), (h * 0.38, 0), (h * 0.38, h), (0, h)], f, min(0.003, h * 0.06))],
}


def hacer(pieza, alto, fino=False, contenido=None):
    parts = HACER[pieza](alto, fino, contenido)
    # It touches the table and measures what the agent asked, whatever the profile did.
    z = np.concatenate([p.verts[:, 2] for p in parts if p.papel not in ("flama", "mecha", "rabito")])
    for p in parts:
        p.verts = (p.verts - np.array([0, 0, z.min()])) * (alto / np.ptp(z))
    return parts
