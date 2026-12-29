"""What floats in a scene: which things warm the air, what is in its way, and the clouds that come out.

aire.py knows about air. This file only reads the solved scene and tells it
where the heat is and where the solids are, for a picture or frame by frame.
"""

from __future__ import annotations

import os

import numpy as np

from . import pelo
from .aire import CUARTO, PASO, Aire, Estela, Fuente, Humo

SERVIDO = 75.0                    # °C of something just served
VAPOR = Humo(grados=SERVIDO, opaca=0.9, blanco=0.995, agua=True)
MECHA = Humo(opaca=4.4, blanco=0.93, tono=(0.93, 0.96, 1.0))
BAJA = Humo(grados=-15.0, opaca=1.0, blanco=0.995, agua=True, lleva=0.04)
PAREJA = {"ligera": 0.28, "densa": 1.0}          # shade per metre, the same everywhere
FLAMA_W, BRASA_W, BRASA_G = 32.0, 1.6, 0.0011
# s the air has been moving when the picture is taken; what spills over the table, less
ANTES, DERRAME = 2.4, 1.25
CELDAS = 420_000
# tracers a second and size of the cells of a cloud, by quality
DETALLE = {"rapida": (500_000, 0.0013), "normal": (1_300_000, 0.0009), "fina": (2_600_000, 0.0007)}


def hay(plano):
    return bool(plano.niebla) or any(c.caliente or c.apagada for c in plano.cosas)


def _puesta(c):
    """Rotation and middle of a thing, moving or not."""
    if c.pose is not None:
        return c.pose
    a, b = np.cos(c.giro), np.sin(c.giro)
    return np.array([[a, -b, 0], [b, a, 0], [0, 0, 1.0]]), np.array(c.at) + [0, 0, c.alto / 2]


class Bulto:
    """A thing in the way of the air, in its own frame."""

    def __init__(self, c):
        from .escena import suelta
        partes = suelta(c)
        self.campo = pelo.Campo([(partes[0].verts, partes[0].caras)], 0.012, res=64)
        c_ = self.campo
        self.radio = float(np.linalg.norm(partes[0].verts, axis=1).max()) + 0.012
        self.lleno = None
        self.boca = None
        if c.contenido:
            v = next(p.verts for p in partes if p.papel == c.contenido)
            self.boca = float(v[:, 2].max()), float(np.hypot(v[:, 0], v[:, 1]).max())
            z = c_.lo[2] + np.arange(c_.n[2]) * c_.paso
            x, y = (c_.lo[k] + np.arange(c_.n[k]) * c_.paso for k in (0, 1))
            r = np.hypot(x[:, None], y[None])[..., None]
            # Below the surface it is as solid as the cup.
            c_.d = np.minimum(c_.d, np.maximum(np.maximum(r - self.boca[1], z - self.boca[0]), -c.alto / 2 + 0.002 - z))
        mecha = [p.verts for p in partes if p.papel == "mecha"]
        if mecha:
            v = mecha[0]
            self.boca = float(v[:, 2].max()), 0.001
            self.punta = v[v[:, 2] > v[:, 2].max() - 0.001].mean(0)

    def dist(self, x, pose):
        """Distance at cells x (n, 3); far away it is only known to be far."""
        R, p = pose
        out = np.full(len(x), 1.0, np.float32)
        d = x - p
        cerca = np.flatnonzero((d * d).sum(1) < self.radio ** 2)
        if not len(cerca):
            return out
        q = d[cerca] @ R
        c = self.campo
        i = np.clip((q - c.lo) / c.paso, 0, c.n - 1.001)
        falta = np.linalg.norm(q - (c.lo + i * c.paso), axis=1)
        b = i.astype(int)
        f = i - b
        val = 0.0
        for k in range(8):
            o = np.array([k & 1, k >> 1 & 1, k >> 2 & 1])
            val = val + np.where(o, f, 1 - f).prod(1) * c.d[tuple((b + o).T)]
        out[cerca] = val + falta
        return out


class Ambiente:
    """The air of a scene, from its first moment on."""

    def __init__(self, plano, calidad="normal", hilos=None, semilla=11):
        self.hilos = hilos or max(1, (os.cpu_count() or 2) // 2)
        self.por_seg, self.celda = DETALLE.get(calidad, DETALLE["normal"])
        self.plano, self.parejo = plano, PAREJA.get(plano.niebla)
        self.cosas = plano.cosas
        self.bultos = {}
        visibles = [c for c in plano.cosas if c.caliente or c.apagada]
        self.aire, self.estelas, self.fuentes = None, [], []
        if not visibles and plano.niebla != "baja":
            return
        self.bultos = {c.id: Bulto(c) for c in plano.cosas}
        for c in plano.cosas:
            if f := self._fuente(c):
                self.fuentes.append(f)
        lo, hi = self._caja(visibles)
        self.aire = Aire(lo, hi, CELDAS, semilla=semilla, hilos=self.hilos, cerrada=plano.niebla == "baja")
        self.quietos = self._quietos({c.id: _puesta(c) for c in plano.cosas})
        self.x = (self.aire.lo + self.aire.x.reshape(-1, 3) * self.aire.h).astype(np.float32)
        self._solidos(plano.cosas)
        self.estelas = [Estela(f, self.por_seg, semilla + i) for i, f in enumerate(self.fuentes) if f.gramos]
        if plano.niebla == "baja":
            self._derrama(semilla)

    def _fuente(self, c):
        R, p = _puesta(c)
        b = self.bultos[c.id]
        if c.caliente:
            z, r = b.boca
            # What still air takes from it, and what the vapour, lighter than air, adds to the push.
            w = 1.45 * 8.0 * np.pi * r * r * (SERVIDO - CUARTO)
            return Fuente(p + R @ [0, 0, z], r * 0.96, w, w / 2500 * 1.6, VAPOR, tope=SERVIDO - CUARTO)
        if c.pieza == "vela":
            punta = p + R @ b.punta
            if c.apagada:
                return Fuente(punta, 0.0009, BRASA_W, BRASA_G, MECHA, tope=350.0)
            return Fuente(punta + [0, 0, 0.012], 0.004, FLAMA_W, 0.0, MECHA)
        return None

    def _caja(self, visibles):
        if self.plano.niebla == "baja":
            p = np.array([c.casco.mean(0) for c in self.cosas])
            a, b = p.min(0) - (0.48, 0.34), p.max(0) + (0.48, 0.46)
            alto = max([0.2] + [f.centro[2] + 0.3 for f in self.fuentes if f.gramos])
            return (*a, -0.02), (*b, alto)
        c = np.array([f.centro for f in self.fuentes if f.gramos])
        r = max(f.radio for f in self.fuentes if f.gramos)
        m = max(0.095, r * 2.2)
        return (*(c.min(0)[:2] - m), min(-0.012, 0)), (*(c.max(0)[:2] + m), c[:, 2].max() + 0.32)

    def _quietos(self, poses):
        return {k: (R.copy(), p.copy()) for k, (R, p) in poses.items()}

    def _solidos(self, cosas, antes=None, dt=0.0):
        """Where the air cannot be, and how fast the solid there goes."""
        a = self.aire
        d = self.x[:, 2].copy()          # the table
        va = None
        for c in cosas:
            pose = _puesta(c)
            e = self.bultos[c.id].dist(self.x, pose)
            if antes is not None and dt:
                R0, p0 = antes[c.id]
                R, p = pose
                if abs(R - R0).max() > 1e-6 or abs(p - p0).max() > 1e-7:
                    va = np.zeros((len(d), 3), np.float32) if va is None else va
                    gana = np.flatnonzero((e < d) & (e < 2 * a.h))
                    q = self.x[gana]
                    va[gana] = (q - ((q - p) @ R @ R0.T + p0)) / dt
            d = np.minimum(d, e)
        a.pone_solidos(d.reshape(a.n), None if va is None else va.reshape(*a.n, 3))

    def _derrama(self, semilla):
        """Cold fog let go over the table: heaps of it, that fall and spread by themselves."""
        a = self.aire
        rng = np.random.default_rng(semilla)
        x = self.x
        alto = np.zeros(len(x), np.float32)
        lo, hi = a.lo[:2] + a.h, a.hi[:2] - a.h
        for _ in range(46):
            c, r = rng.uniform(lo, hi), rng.uniform(0.04, 0.12)
            alto = np.maximum(alto, rng.uniform(0.35, 1) * 0.15 * np.exp(-((x[:, :2] - c) ** 2).sum(1) / r ** 2 * 1.4))
        ahi = np.clip((alto - x[:, 2]) / a.h, 0, 1) * (x[:, 2] > 0) * (1 - a.solido.ravel())
        dt = BAJA.grados - CUARTO
        a.c[..., 3] += (ahi * dt).reshape(a.n).astype(np.float32)
        n = int(self.por_seg * 4)
        cual = rng.choice(len(x), n, p=ahi / ahi.sum())
        e = Estela(Fuente(np.zeros(3), 0.0, 0.0, 0.0, BAJA), 1, semilla)
        e.p = (x[cual] + (rng.random((n, 3)) - 0.5) * a.h).astype(np.float32)
        e.m = float(ahi.sum()) * a.h ** 3 * BAJA.lleva * 1000 / n
        self.estelas.append(e)

    def corre(self, segundos, cosas=None):
        """Let the air go on. cosas: the things where they are at the end of that time."""
        if not self.aire:
            return self
        n = max(1, round(segundos / PASO))
        dt = segundos / n
        fin = {c.id: _puesta(c) for c in cosas} if cosas else self.quietos
        movio = any(abs(fin[k][0] - R).max() > 1e-6 or abs(fin[k][1] - p).max() > 1e-6 for k, (R, p) in self.quietos.items())
        if movio:
            self._solidos(cosas, self.quietos, segundos)
        elif self.aire.va is not None:
            self.aire.va = None
        for _ in range(n):
            self.aire.paso(self.fuentes, dt)
            for e in self.estelas:
                e.paso(self.aire, dt)
        self.quietos = self._quietos(fin)
        return self

    def _suelta(self, lo, g, celda):
        """The fog goes on past what is solved: it thins out instead of ending in a line."""
        for ax in (0, 1):
            x = lo[ax] + np.arange(g.shape[ax]) * celda
            a, b = self.aire.lo[ax], self.aire.hi[ax]
            w = np.clip(np.minimum(x - a, b - x) / (0.22 * (b - a)), 0, 1)
            g = g * (w * w * (3 - 2 * w)).reshape([-1 if k == ax else 1 for k in range(3)]).astype(np.float32)
        return g

    def nubes(self, clave="n"):
        """(what cycles_dentro.py reads about each cloud, its grids)."""
        dice, mallas = [], {}
        celda = self.celda if self.plano.niebla != "baja" else self.celda * 2.8
        for i, e in enumerate(self.estelas):
            lo, g = e.sombra(self.aire, celda)
            if e.f.humo is BAJA:
                g = self._suelta(lo, _suave(g), celda)
            k = f"{clave}{i}"
            mallas[k] = g
            h = e.f.humo
            dice.append({"clave": k, "lo": [float(q) for q in lo], "celda": celda, "blanco": h.blanco, "tono": list(h.tono), "adelante": 0.62 if h.agua else 0.45})
        return dice, mallas


def _suave(g):
    """Few tracers for so much fog: each cell is told with its neighbours."""
    for ax in range(3):
        a = np.moveaxis(np.pad(g, [(1, 1) if k == ax else (0, 0) for k in range(3)]), ax, 0)
        g = np.moveaxis(a[:-2] * 0.25 + a[1:-1] * 0.5 + a[2:] * 0.25, 0, ax)
    return g


def respirar(plano, calidad="normal", hilos=None):
    """The air of a picture, after a while of moving."""
    return Ambiente(plano, calidad, hilos).corre(DERRAME if plano.niebla == "baja" else ANTES)
