"""Animals as a system: bones with flesh, in zones, and the coat reads the zones.

An animal is a list of `Hueso`: two points, a radius at each, and the zone it
belongs to. The skin is the smooth union of them all. Nothing is sculpted: a
different pose moves points, a different animal changes the list.

The same bones say how hair grows. Each one points away from the nose or
towards its own tip, and the direction at any place is the blend of the bones
around it, so the flow is continuous and there is no whorl on the back.

Points are in cm for an animal drawn at its usual height, facing -y, standing
on z = 0. The sitting pose, the height and the default colours come from the
cats of ISyWorld (salas/gatos.js, vida/cuerpo.js).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import lru_cache

import numpy as np

from . import pelo
from .pelo import _unit


@dataclass(frozen=True)
class Hueso:
    zona: str
    a: tuple
    b: tuple
    ra: float
    rb: float
    une: float = 1.2               # how far it melts into the rest, cm
    ancho: tuple = (1, 1, 1)       # an egg instead of a ball: stretch per axis
    crece: tuple | None = None     # which way its hair grows; along the bone when not said


@dataclass(frozen=True)
class Zona:
    largo: float                   # times the length of the coat
    inclina: float                 # degrees from straight up
    mechon: float = 1.0            # times how much it gathers
    claro: float = 0.0             # 0 the coat's colour, 1 the light one (belly, muzzle)


# ---------------------------------------------------------------------- cat
ZONAS_GATO = {
    "craneo": Zona(0.42, 68, 0.6), "frente": Zona(0.28, 70, 0.6), "mejilla": Zona(0.72, 60, 0.7, claro=0.25), "nariz": Zona(0.0, 0),
    "puente": Zona(0.13, 74, 0.5), "hocico": Zona(0.13, 64, 0.4, claro=1.0), "menton": Zona(0.18, 60, 0.5, claro=1.0), "oreja": Zona(0.15, 74, 0.5),
    "cuello": Zona(0.85, 63, 0.75), "pecho": Zona(1.35, 58, 0.95, claro=0.9), "lomo": Zona(0.66, 73, 0.6), "costado": Zona(0.7, 71, 0.6),
    "panza": Zona(1.3, 62, 0.8, claro=0.6), "anca": Zona(0.68, 71, 0.6), "muslo": Zona(0.64, 70, 0.6), "brazo": Zona(0.45, 70, 0.6), "pata": Zona(0.2, 68, 0.5, claro=0.8),
    "cola": Zona(1.0, 75, 0.55),
}
OJO = {"centro": (1.92, -6.0, 25.6), "radio": 1.16, "mira": (0.27, -1.0, 0.03), "ancho": 1.07, "alto": 0.86, "gira": 14, "ve": (0.24, -1.0, 0.03)}


def _par(*huesos):
    """Both sides of the body."""
    otro = lambda p: (-p[0], *p[1:])
    return [h for o in huesos for h in (o, Hueso(o.zona, otro(o.a), otro(o.b), o.ra, o.rb, o.une, o.ancho, o.crece and otro(o.crece)))]


def gato_sentado():
    H = Hueso
    cola = [(0, 11.4, 3.0), (3.6, 13.0, 2.0), (7.6, 11.6, 1.7), (10.2, 7.8, 1.7), (10.8, 3.2, 1.7), (9.6, -1.2, 1.7), (7.2, -4.8, 1.7), (4.6, -7.4, 1.6)]
    return [
        H("anca", (0, 5.6, 6.6), (0, 4.6, 8.0), 6.4, 6.6, 2.5, crece=(0, 0.35, -1)),
        H("lomo", (0, 4.2, 9.5), (0, 0.4, 16.0), 6.2, 4.7, 2.5, crece=(0, 0.55, -1)),
        H("panza", (0, -1.0, 8.5), (0, -1.6, 13.0), 4.2, 4.2, 2.5, crece=(0, -0.1, -1)),
        H("pecho", (0, -2.6, 13.4), (0, -2.6, 17.0), 3.7, 3.4, 2.2, crece=(0, -0.05, -1)),
        H("cuello", (0, -0.4, 17.0), (0, -2.4, 22.0), 4.0, 3.5, 2.2, crece=(0, 0.35, -1)),
        *_par(H("muslo", (4.4, 4.2, 5.4), (4.9, 1.0, 5.0), 4.3, 3.3, 1.6, (0.8, 1, 1.12), (0, -0.25, -1)),
              H("pata", (5.2, 1.2, 1.5), (5.4, -3.6, 1.25), 1.5, 1.35, 1.0, (1.1, 1, 0.92), (0, -1, -0.15)),
              H("brazo", (3.0, -2.4, 13.6), (2.6, -4.2, 6.6), 2.6, 1.75, 1.8, crece=(0, 0.05, -1)),
              H("brazo", (2.6, -4.2, 6.6), (2.35, -5.0, 1.9), 1.7, 1.35, 1.0, crece=(0, 0.05, -1)),
              H("pata", (2.35, -5.2, 1.35), (2.4, -6.7, 1.15), 1.45, 1.3, 0.8, (1.12, 1, 0.9), (0, -1, -0.2)),
              *(H("pata", (2.4 + dx, -7.0 + abs(dx) * 0.25, 0.95), (2.4 + dx, -7.5 + abs(dx) * 0.35, 0.8), 0.74, 0.62, 0.12, crece=(0, -1, -0.3)) for dx in (-1.05, -0.36, 0.36, 1.05)),
              *(H("pata", (5.4 + dx, -4.4 + abs(dx) * 0.25, 0.95), (5.4 + dx, -4.9 + abs(dx) * 0.35, 0.8), 0.72, 0.6, 0.12, crece=(0, -1, -0.3)) for dx in (-1.0, -0.34, 0.34, 1.0)),
              H("mejilla", (2.5, -4.3, 24.0), (1.9, -5.5, 23.5), 2.1, 1.65, 0.8),
              H("hocico", (0.86, -7.35, 23.45), (0.95, -7.95, 23.35), 1.18, 1.0, 0.25)),
        H("craneo", (0, -2.8, 25.5), (0, -3.6, 25.6), 4.15, 3.75, 1.0, (1.13, 1, 0.92)),
        H("frente", (0, -4.6, 27.0), (0, -5.2, 26.6), 2.3, 1.9, 0.9, (1.25, 1, 1)),
        H("puente", (0, -5.9, 25.9), (0, -8.1, 24.7), 1.15, 0.78, 0.45),
        H("menton", (0, -6.9, 22.65), (0, -7.5, 22.5), 0.95, 0.8, 0.35),
        H("nariz", (0, -8.6, 24.62), (0, -9.05, 24.22), 0.5, 0.33, 0.1, (1.5, 1, 1)),
        # Its bones barely melt into each other: they are one round thing, not a row of beads.
        *(H("cola", p, q, 1.55 - 0.07 * i, 1.48 - 0.07 * i, 0.15 if i else 0.8) for i, (p, q) in enumerate(zip(cola, cola[1:]))),
    ]


NARIZ_GATO = np.array([0, -8.5, 24.35])
CABEZA = ("craneo", "frente", "mejilla", "puente", "hocico", "menton", "nariz", "oreja")


def _hueso(h, x):
    e = np.array(h.ancho, float)
    a, b = np.array(h.a, float), np.array(h.b, float)
    ab = b - a
    t = (((x - a) @ ab) / max(ab @ ab, 1e-9)).clip(0, 1)
    p = x - (a + t[..., None] * ab)
    r = h.ra + (h.rb - h.ra) * t
    if h.ancho == (1, 1, 1):
        return np.linalg.norm(p, axis=-1) - r
    n = np.linalg.norm(p / e, axis=-1)
    return n * (n - r) / np.maximum(np.linalg.norm(p / e ** 2, axis=-1), 1e-6)


def _junta(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h ** 3 * k / 6


def _oreja(x, lado):
    """A cone pressed flat and hollowed from the front."""
    p = x * (lado, 1, 1)
    base, tip = np.array([2.8, -2.9, 27.3]), np.array([4.3, -2.8, 32.0])
    ax = tip - base
    alto = np.linalg.norm(ax)
    ax = ax / alto
    frente = _unit(np.array([0.42, -1.0, 0.25]) - (np.array([0.42, -1.0, 0.25]) @ ax) * ax)
    cruz = np.cross(ax, frente)
    q = p - base
    t, u, v = q @ ax, q @ cruz, q @ frente

    def cono(t, u, v, r, largo, fondo):
        w = r * np.sqrt(np.clip(1 - np.clip(t / largo, 0, 1), 0, 1) ** 1.35 + 0.012)
        d = np.sqrt(u ** 2 + (v / fondo) ** 2) - w
        return np.maximum(d * 0.75, np.maximum(t - largo, -t - 1.2))
    fuera = cono(t, u, v, 2.45, alto, 0.62)
    dentro = cono(t - 0.35, u, v - 0.7, 2.1, alto - 0.75, 0.66)
    return np.maximum(fuera, -dentro), dentro


def _ojo(lado):
    c = np.array(OJO["centro"]) * (lado, 1, 1)
    f = _unit(np.array(OJO["mira"], float) * (lado, 1, 1))
    r = _unit(np.cross(f, (0, 0, 1.0)))
    u = np.cross(r, f)
    a = np.radians(OJO["gira"]) * -lado
    return c, f, r * np.cos(a) + u * np.sin(a), u * np.cos(a) - r * np.sin(a)


def _rendija(x, lado):
    """Inside the opening of the eyelids: positive, 0 at their edge (cm)."""
    c, f, r, u = _ojo(lado)
    p = x - c
    s, v = p @ r / OJO["ancho"], p @ u
    borde = OJO["alto"] * np.clip(1 - np.abs(s) ** 2.2, 0, 1) * np.where(v > 0, 0.92, 0.95)
    lejos = np.hypot(np.maximum(np.abs(v) - borde, 0), np.maximum(np.abs(s) - 1, 0) * OJO["ancho"])
    return np.where(p @ f > 0, np.where(lejos > 0, -lejos, borde - np.abs(v)), -9.0)


@dataclass
class Animal:
    huesos: list
    zonas: dict
    alto: float                    # cm of the drawing, to the tip of the ears
    caja: tuple                    # where its skin is, cm: low corner and high corner
    cabeza: tuple                  # the part that needs finer detail
    oidos: bool = True
    ojos: bool = True

    def piel(self, x):
        """Signed distance to the skin at points in cm."""
        d = None
        for h in self.huesos:
            di = _hueso(h, x)
            d = di if d is None else _junta(d, di, h.une * 2)
        d = d + 0.2 * boca(x)          # the crease of the mouth
        if self.oidos:
            for s in (-1, 1):
                d = _junta(d, _oreja(x, s)[0], 0.5)
        if self.ojos:
            for s in (-1, 1):
                c = _ojo(s)[0]
                bola = np.linalg.norm(x - c, axis=-1) - OJO["radio"]
                d = _junta(d, np.maximum(bola - 0.2, _rendija(x, s) * 0.8), 0.35)   # eyelids
                d = np.maximum(d, np.where(bola < 1.5, _rendija(x, s) * 0.8, -9.0))        # and the slit between them
        return d

    def pesos(self, x):
        """How much of each zone there is at points on the skin, and the blended growth."""
        nombres = list(self.zonas)
        w = np.zeros((*x.shape[:-1], len(nombres)))
        crece = np.zeros(x.shape)
        ds = [_hueso(h, x) for h in self.huesos]
        todo = [(h.zona, d, h) for h, d in zip(self.huesos, ds)]
        if self.oidos:
            todo += [("oreja", _oreja(x, s)[0], None) for s in (-1, 1)]
        low = np.minimum.reduce([d for _, d, _ in todo])
        todos = 0.0
        for zona, d, h in todo:
            k = np.exp(-(d - low) / 0.45)
            todos = todos + k
            w[..., nombres.index(zona)] += k
            if zona == "oreja":
                way = np.broadcast_to((0, 0, 1.0), x.shape)
            elif zona in CABEZA:
                away = _unit(x - NARIZ_GATO)
                back = ((x[..., 1] + 4.5) / 3.5).clip(0, 1)[..., None]   # behind the ears it already falls
                way = away * (1 - back) + np.array([0, 0.5, -1.0]) * back
            else:
                way = np.broadcast_to(_unit(np.array(h.crece if h.crece else np.subtract(h.b, h.a), float)), x.shape)
            crece += k[..., None] * way
        return w / w.sum(-1, keepdims=True), crece / todos[..., None]


    def reglas(self, f: pelo.Formato, escala):
        """pelo.Reglas for this body: the zones read at any place."""
        z = list(self.zonas.values())
        tabla = np.array([[k.largo, k.inclina, k.mechon] for k in z])

        def en(metros):
            x = np.asarray(metros) / escala
            w, crece = self.pesos(x)
            largo, inclina, mechon = (w @ tabla).T
            calva = w[:, list(self.zonas).index("nariz")]
            puebla = 1 - _paso(calva, 0.35, 0.6)
            if self.ojos:
                puebla = puebla * (1 - _paso(np.maximum(_rendija(x, -1), _rendija(x, 1)), -0.24, -0.1))
            puebla = puebla * (1 - 0.9 * _paso(boca(x), 0.4, 0.8))
            if self.oidos:       # inside the ear: few and longer, from the edge towards the middle
                hueco = 1 - _paso(np.minimum(_oreja(x, -1)[1], _oreja(x, 1)[1]), 0.05, 0.25)
                largo, inclina = largo + hueco * 0.4, inclina * (1 - hueco * 0.3)
                puebla = puebla * (1 - 0.72 * hueco)
                crece = crece + hueco[:, None] * np.stack([-np.sign(x[:, 0]) * 0.7, -0.5 + 0 * x[:, 0], 0 * x[:, 0]], 1)
            return pelo.Reglas(np.maximum(largo, 0.05) * f.largo, inclina, mechon * f.mechon, np.maximum(puebla, 1e-6), crece)
        return en


def _paso(x, a, b):
    t = ((x - a) / (b - a)).clip(0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ meshing
def piel_malla(f, lo, hi, paso):
    """Surface nets: the zero of f(points) as quads. Returns (verts, caras, grid of f)."""
    n = np.ceil((np.array(hi) - lo) / paso).astype(int) + 1
    g = np.empty(tuple(n))
    y, z = np.meshgrid(np.arange(n[1]) * paso + lo[1], np.arange(n[2]) * paso + lo[2], indexing="ij")
    for i in range(n[0]):
        g[i] = f(np.stack([np.full_like(y, lo[0] + i * paso), y, z], -1))
    s = g < 0
    esq = np.array([[a, b, c] for a in (0, 1) for b in (0, 1) for c in (0, 1)])
    corta = np.zeros(tuple(n - 1), bool)
    first = s[:-1, :-1, :-1]
    for a, b, c in esq[1:]:
        corta |= s[a:n[0] - 1 + a, b:n[1] - 1 + b, c:n[2] - 1 + c] != first
    cel = np.argwhere(corta)
    val = np.stack([g[tuple((cel + e).T)] for e in esq], 1)
    suma, cuenta = np.zeros((len(cel), 3)), np.zeros(len(cel))
    for i in range(8):
        for j in range(i + 1, 8):
            if np.abs(esq[i] - esq[j]).sum() == 1:
                on = (val[:, i] < 0) != (val[:, j] < 0)
                t = val[on, i] / (val[on, i] - val[on, j])
                suma[on] += esq[i] + t[:, None] * (esq[j] - esq[i])
                cuenta[on] += 1
    verts = (cel + suma / cuenta[:, None]) * paso + lo
    quien = np.full(tuple(n), -1)
    quien[tuple(cel.T)] = np.arange(len(cel))
    caras = []
    for ax in range(3):
        u, v = (ax + 1) % 3, (ax + 2) % 3
        sl = [slice(None)] * 3
        sl2 = [slice(None)] * 3
        sl[ax], sl2[ax] = slice(0, -1), slice(1, None)
        p = np.argwhere(s[tuple(sl)] != s[tuple(sl2)])
        p = p[(p[:, u] > 0) & (p[:, v] > 0)]
        eu, ev = np.eye(3, dtype=int)[u], np.eye(3, dtype=int)[v]
        q = np.stack([quien[tuple((p - k).T)] for k in (0 * eu, eu, eu + ev, ev)], 1)
        dentro = s[tuple(p.T)]
        caras.append(np.where(dentro[:, None], q, q[:, ::-1]))
    caras = np.concatenate(caras)
    return verts, caras[(caras >= 0).all(1)], g


# ------------------------------------------------------------------- colour
def lineal(hx):
    v = np.array([int(hx[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def _nube(x, escala, semilla):
    """Smooth noise around 0."""
    return pelo._ondas(np.asarray(x), escala, np.random.default_rng(semilla), 9)[..., 0]


def rayas(a: Animal, x, w):
    """Tabby: 0 to 1, how much of the dark mark there is. Every zone has its own way of being striped."""
    z = {k: w[..., i] for i, k in enumerate(a.zonas)}
    banda = lambda u, filo=0.2: _paso(np.sin(2 * np.pi * u), filo - 0.35, filo + 0.35)
    nube = _nube(x, 9, 3)
    roto = _paso(_nube(x, 5, 4), -1.1, -0.2)
    lado = _paso(x[..., 1] + 0.9 * np.abs(x[..., 0]), 0.2, 2.6)       # not on the chest
    tronco = banda(x @ np.array([0, 0.48, -0.88]) / 3.9 + 0.16 * nube, 0.0) * roto * lado
    dorso = _paso(-np.abs(x[..., 0]), -1.5, -0.5) * _paso(x[..., 1], 0.5, 3)
    tronco = np.maximum(tronco, 0.8 * dorso)
    aro = banda(x[..., 2] / 2.3 + 0.12 * nube, 0.35) * 0.85
    cola = [h for h in a.huesos if h.zona == "cola"]
    d = np.stack([_hueso(h, x) for h in cola]) if cola else np.zeros((1, *x.shape[:-1]))
    i = d.argmin(0)
    va = np.zeros(x.shape[:-1])
    largo = 0.0
    for k, h in enumerate(cola):
        p, q = np.array(h.a), np.array(h.b)
        tt = ((x - p) @ (q - p) / ((q - p) @ (q - p))).clip(0, 1)
        va = np.where(i == k, largo + tt * np.linalg.norm(q - p), va)
        largo += np.linalg.norm(q - p)
    anillo = np.maximum(banda(va / 3.6, 0.15), 0.7 * _paso(va, largo - 2.4, largo - 1.2))
    eme = _paso(np.cos(2 * np.pi * np.abs(x[..., 0]) / (1.05 + 0.12 * (x[..., 2] - 26).clip(0, 3))), 0.15, 0.75) * _paso(x[..., 2], 26.3, 27.0) * _paso(-np.abs(x[..., 0]), -3.0, -2.3)
    q = x[..., 2] - 0.22 * (x[..., 1] + 6)
    bigote = (np.exp(-((q - 25.0) / 0.32) ** 2) + np.exp(-((q - 23.5) / 0.34) ** 2)) * _paso(np.abs(x[..., 0]), 2.9, 3.7)
    return (tronco * sum(z[k] for k in ("lomo", "costado", "anca", "muslo", "cuello", "panza") if k in z) + aro * z["brazo"] + aro * 0.6 * z["pata"]
            + anillo * z["cola"] + eme * (z["craneo"] + z["frente"]) + bigote * (z["mejilla"] + z["craneo"])).clip(0, 1)


def boca(x):
    """0 to 1 on the line of the mouth: down from the nose and out below each whisker pad."""
    z = 23.05 - 0.55 * np.exp(-((np.abs(x[..., 0]) - 0.85) / 0.55) ** 2) + 0.12 * np.abs(x[..., 0])
    linea = np.exp(-((x[..., 2] - z) / 0.13) ** 2) * _paso(-np.abs(x[..., 0]), -1.8, -1.4)
    surco = np.exp(-(x[..., 0] / 0.08) ** 2) * _paso(x[..., 2], 22.9, 23.05) * _paso(-x[..., 2], -24.3, -24.15)
    return np.maximum(linea, surco) * _paso(-x[..., 1], 6.6, 7.2)


def pinta(a: Animal, x, base, marca, claro):
    """Linear colour of the coat at points in cm."""
    w, _ = a.pesos(x)
    c = w @ np.array([k.claro for k in a.zonas.values()])
    if a.ojos:       # the pale rim every tabby has around the eyes
        r = np.maximum(_rendija(x, -1), _rendija(x, 1))
        c = np.maximum(c, 0.75 * _paso(r, -0.75, -0.35))
    if a.oidos:      # and the tufts inside the ears
        c = np.maximum(c, 0.7 * (1 - _paso(np.minimum(_oreja(x, -1)[1], _oreja(x, 1)[1]), 0.0, 0.2)))
    c = _paso(c + 0.12 * _nube(x, 2.5, 6), 0.25, 0.8)[..., None]
    m = (0.96 * rayas(a, x, w))[..., None]
    out = (base * (1 - m) + marca * m) * (1 - c) + claro * c
    return out * (1 - 0.8 * boca(x))[..., None]


def color_piel(a: Animal, x, pelaje_):
    """What shows between the hairs, and where there are none."""
    w, _ = a.pesos(x)
    out = pelaje_ * 0.45
    nariz = _paso(w[:, list(a.zonas).index("nariz")], 0.35, 0.55)[:, None]
    out = out * (1 - nariz) + np.array([0.50, 0.19, 0.16]) * nariz
    hoyo = np.minimum(*(np.linalg.norm((x - (s * 0.38, -9.2, 24.18)) / (1, 1, 0.7), axis=1) for s in (-1, 1)))
    out = out * (0.12 + 0.88 * _paso(hoyo, 0.1, 0.24))[:, None]
    out = out * (1 - 0.8 * _paso(boca(x), 0.2, 0.7))[:, None]
    if a.oidos:
        rosa = (1 - _paso(np.minimum(_oreja(x, -1)[1], _oreja(x, 1)[1]), 0.05, 0.3))[:, None]
        out = out * (1 - rosa) + np.array([0.62, 0.40, 0.34]) * rosa
    if a.ojos:
        linea = _paso(np.maximum(_rendija(x, -1), _rendija(x, 1)), -0.2, -0.1)[:, None]
        out = out * (1 - linea) + np.array([0.02, 0.011, 0.008]) * linea
    return out


# ------------------------------------------------------------------- the cat
@lru_cache(1)
def gato():
    return Animal(gato_sentado(), ZONAS_GATO, 32.3, ((-9.5, -10.5, -0.6), (13.5, 16.0, 33.0)), ((-6.5, -10.5, 21.0), (6.5, 3.0, 33.0)))


ANIMALES = {"gato": gato}


@lru_cache(4)
def envoltura(nombre, fino):
    """Its outline with a short coat on, in cm: what the review measures and what others keep away from."""
    a = ANIMALES[nombre]()
    lo, hi = np.array(a.caja[0]) - 1.5, np.array(a.caja[1]) + 1.5
    v, c, _ = piel_malla(lambda x: a.piel(x) - 0.45, lo, hi, 0.45 if fino else 0.8)
    return v, c


@lru_cache(2)
def _cuerpo(nombre):
    """Skin meshes and distances, in cm: the body coarse, the head fine."""
    return _mallas(ANIMALES[nombre]())


@lru_cache(4)
def trozo(nombre, cual):
    """The same animal in two pieces, for when it moves: "cola" and "sin_cola". (animal, skins, distances) in cm."""
    a = ANIMALES[nombre]()
    if cual == "sin_cola":
        a, cuerpo, cabeza, campo = _mallas(replace(a, huesos=[h for h in a.huesos if h.zona != "cola"]))
        return a, [cuerpo, cabeza], campo
    cola = [h for h in a.huesos if h.zona == "cola"]
    p = np.array([x for h in cola for x in (h.a, h.b)])
    a = replace(a, huesos=cola, oidos=False, ojos=False, caja=(tuple(p.min(0) - 1.8), tuple(p.max(0) + 1.8)))
    lo, hi = np.array(a.caja[0]) - 4.0, np.array(a.caja[1]) + 4.0
    v, c, g = piel_malla(a.piel, lo, hi, 0.2)
    return a, [(v, c)], (g, lo, 0.2)


def _mallas(a):
    lo, hi = np.array(a.caja[0]), np.array(a.caja[1])
    paso = 0.25
    aire = 5.0
    v, c, g = piel_malla(a.piel, lo - aire, hi + aire, paso)
    hv, hc, _ = piel_malla(a.piel, np.array(a.cabeza[0]), np.array(a.cabeza[1]), 0.085)
    # The coarse body steps aside where the fine head is.
    m = v[c].mean(1)
    fuera = (m[:, 2] < a.cabeza[0][2] + 0.4)
    return a, (v, c[fuera]), (hv, hc), (g, lo - aire, paso)


def cara_desde(nombre):
    """Share of the height where its head starts."""
    a = ANIMALES[nombre]()
    return (a.cabeza[0][2] + 0.6) / a.alto


def vestir(nombre, alto, f: pelo.Formato, colores, pixel, semilla=0, tope=420_000):
    """Everything to draw one animal standing at the origin, in metres.

    colores: base, marca, claro as linear rgb. Returns (skins, coat, whiskers, eyes).
    """
    a, cuerpo, cabeza, (g, lo, paso) = _cuerpo(nombre)
    k = alto / a.alto
    base, marca, claro = colores
    campo = pelo.Campo.de((g * k).astype(np.float32), lo * k, paso * k)
    pieles = [(v * k, c) for v, c in (cuerpo, cabeza)]
    abrigo = pelo.pelaje(pieles, f, semilla=semilla, campo=campo, reglas=a.reglas(f, k))
    h = pelo.dibujar(abrigo, pixel, tope, semilla + 1, cubre=5.0)
    h.tinte = pinta(a, h.puntos[:, 0] / k, base, marca, claro)
    colgadas = [(v, c, color_piel(a, v / k, pinta(a, v / k, base, marca, claro))) for v, c in pieles]
    ojos = []
    for s in (-1, 1) if a.ojos else ():
        z = _unit(np.array(OJO["ve"], float) * (s, 1, 1))      # where it looks, which is not where the lids open
        y = _unit(np.array([0, 0, 1.0]) - z[2] * z)
        ojos.append((np.array(_ojo(s)[0]) * k, np.stack([np.cross(y, z), y, z], 1), OJO["radio"] * k))
    return colgadas, h, bigotes(a, k, semilla, pixel), ojos


def bigotes(a, k, semilla, pixel=0.0):
    """Whiskers are the same rod as any hair, only thick: they hold themselves out."""
    rng = np.random.default_rng(semilla + 9)
    f = pelo.Formato(largo=0.065 * k * 100, grosor=320e-6)
    raiz, sale, largo = [], [], []
    for s in (-1, 1):
        for i in range(12):
            fila, col = divmod(i, 4)
            raiz.append((s * (1.05 + 0.27 * col), -8.55 + 0.42 * col, 23.95 - 0.33 * fila))
            sale.append((s * (1.0 + 0.1 * col), -0.55 + 0.33 * col, 0.28 - 0.26 * fila))
            largo.append((0.62 + 0.13 * col) * rng.uniform(0.9, 1.15))
        for i in range(3):
            raiz.append((s * (1.75 + 0.25 * i), -6.75 + 0.15 * i, 27.05))
            sale.append((s * (0.25 + 0.2 * i), -0.6, 1.0))
            largo.append(0.5)
    raiz, largo = np.array(raiz), np.array(largo) * f.largo
    for _ in range(12):      # down to the skin
        e = 0.02
        d = a.piel(raiz)
        n = np.stack([a.piel(raiz + e * u) - d for u in np.eye(3)], -1) / e
        raiz = raiz - 0.8 * d[:, None] * _unit(n)
    sale = _unit(np.array(sale) + rng.normal(0, 0.05, (len(raiz), 3)))
    q = pelo.colgar(sale, f.caida(largo)) * largo[:, None, None]
    s = np.linspace(0, 1, q.shape[1])
    radio = max(f.grosor / 2, pixel * 0.3) * np.interp(s, [0, 1], [1, 0.15])
    return pelo.Hebras((raiz[:, None] * k + q).astype(np.float32), np.tile(radio, (len(raiz), 1)).astype(np.float32), np.full(len(raiz), 0.5, np.float32), np.full((len(raiz), 3), 0.8))
