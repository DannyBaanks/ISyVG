"""One air for the whole scene: it warms, rises, tangles and goes around things.

Nobody draws a curl. A thing says how much heat it gives and what it lets go;
the air is solved (Boussinesq, on a grid) and carries that along. Steam, smoke
and fog are the same thing with other numbers (Humo): what is seen is worked
out from them, so steam fades by itself where the mix can no longer hold drops.

Two scales. The motion lives on a coarse grid, because at this size the air has
no smaller eddies: viscosity kills them under about a millimetre or two. What it
carries lives on tracers, because smoke hardly spreads by itself: its sheets
stay thin while the air folds them.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np

G = 9.81
CUARTO = 20.0                     # °C in the room
HUMEDAD = 0.5
RHO_CP = 1.2 * 1005               # J/(m³ K): what it takes to warm the air
NU = 1.5e-5                       # m²/s: viscosity of air, and close to how heat spreads
PASO = 1 / 60                     # s


def satura(t):
    """Water that air can hold as vapour, kg/m³, at t °C (Magnus)."""
    return 1.323 / (t + 273.15) * np.exp(17.62 * t / (243.12 + t)) * 1.0


@dataclass(frozen=True)
class Humo:
    """The one format. Everything that floats in the air is this with other numbers."""
    grados: float = 0.0           # °C of what gives it off; only matters if it is water
    opaca: float = 4.4            # m² of shade per gram in the air
    blanco: float = 0.9           # share of light it scatters instead of eating
    tono: tuple = (1.0, 1.0, 1.0)
    agua: bool = False            # drops: they are gone where the air is dry enough
    lleva: float = 0.0            # kg/m³ of drops it already carries when it starts

    def queda(self, dt):
        """Share still seen where the air is dt degrees from the room."""
        if not self.agua:
            return np.ones_like(dt)
        lejos = self.grados - CUARTO
        f = np.clip(dt / lejos, 1e-4, 1)
        seco = HUMEDAD * satura(CUARTO)
        pone = satura(self.grados) + self.lleva - seco
        gotas = seco + f * pone - satura(CUARTO + f * lejos)
        return np.clip(gotas / (f * pone), 0, 1).astype(np.float32)


@dataclass
class Fuente:
    """A disc that heats the air over it and lets something go."""
    centro: np.ndarray            # (3,) m
    radio: float
    vatios: float                 # heat given to the air; negative chills it
    gramos: float                 # per second
    humo: Humo
    tope: float = 900.0           # °C over the room it cannot pass
    desde: float = -1e9
    hasta: float = 1e9


class Aire:
    """The air in a box. Velocity in m/s, temperature as degrees over the room."""

    def __init__(self, lo, hi, celdas=360_000, paso=None, semilla=1, hilos=None, cerrada=False):
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        self.h = paso or max(0.0035, float(np.prod(hi - lo) / celdas) ** (1 / 3))
        self.n = tuple(int(_facil(np.ceil(x / self.h))) for x in hi - lo)
        self.lo = lo
        self.hi = lo + np.array(self.n) * self.h
        self.c = np.zeros((*self.n, 4), np.float32)          # u v w T
        self.x = np.stack(np.meshgrid(*(np.arange(k, dtype=np.float32) for k in self.n), indexing="ij"), -1)
        self.solido = np.zeros(self.n, np.float32)
        self.va = None
        k = [np.fft.fftfreq(m, self.h) * 2 * np.pi for m in self.n[:2]] + [np.fft.rfftfreq(self.n[2], self.h) * 2 * np.pi]
        self.k = np.stack(np.meshgrid(*k, indexing="ij"), -1).astype(np.float32)
        self.k2 = (self.k ** 2).sum(-1)
        self.k2[0, 0, 0] = 1
        self.cerrada = cerrada        # walls at the sides, so what is heavy stays
        self.orilla = self._orilla()
        self.rng = np.random.default_rng(semilla)
        self.brisa = self._brisa()
        self.hilos = ThreadPoolExecutor(hilos or 2)
        self.nh = hilos or 2
        self.t = 0.0

    def _orilla(self):
        """The box has no walls: near its sides and top the air forgets where it came from."""
        out = np.ones(self.n, np.float32)
        for ax in (2,) if self.cerrada else range(3):
            m = self.n[ax]
            i = np.arange(m)
            d = np.minimum(i, m - 1 - i) if ax < 2 else m - 1 - i
            w = np.clip(d / 6, 0, 1)
            out *= (w * w * (3 - 2 * w)).reshape([-1 if a == ax else 1 for a in range(3)]).astype(np.float32)
        return out

    def _brisa(self, fuerza=0.025):
        """A room is never still: slow, wide, faint swirls."""
        x = self.lo + self.x * self.h
        out = []
        for _ in range(10):
            d = self.rng.normal(size=3)
            k = d / np.linalg.norm(d) * 2 * np.pi / self.rng.uniform(0.12, 0.5)
            a = np.cross(k, self.rng.normal(size=3))
            a *= fuerza * 0.7 / np.linalg.norm(a)
            out.append((a.astype(np.float32), (x @ k + self.rng.uniform(0, 6.3)).astype(np.float32), self.rng.uniform(0.4, 1.8)))
        return out

    def soplo(self):
        return sum(np.cos(f + w * self.t)[..., None] * a for a, f, w in self.brisa)

    # ------------------------------------------------------------ carrying
    def _lee(self, c, p, extremos=False):
        """Values of the grid at points p, in cells. Trilinear."""
        p = np.clip(p, 0, np.array(self.n, np.float32) - 1.001)
        i = p.astype(np.int32)
        f = p - i
        s1, s2 = self.n[1] * self.n[2], self.n[2]
        b = i[:, 0] * s1 + i[:, 1] * s2 + i[:, 2]
        x, y, z = f[:, 0:1], f[:, 1:2], f[:, 2:3]
        lo = hi = None

        def par(o):
            nonlocal lo, hi
            a, d = c[b + o], c[b + o + 1]
            if extremos:
                lo = np.minimum(a, d) if lo is None else np.minimum(lo, np.minimum(a, d))
                hi = np.maximum(a, d) if hi is None else np.maximum(hi, np.maximum(a, d))
            return a + (d - a) * z
        a, d = par(0), par(s2)
        e, g = par(s1), par(s1 + s2)
        a += (d - a) * y
        e += (g - e) * y
        a += (e - a) * x
        return (a, lo, hi) if extremos else a

    def _reparte(self, f, n):
        """f(start, stop) over n points, in several threads."""
        m = max(1, min(self.nh * 2, n // 20_000))
        cortes = np.linspace(0, n, m + 1).astype(int)
        list(self.hilos.map(lambda ab: f(*ab), zip(cortes, cortes[1:])))

    def _llevar(self, dt):
        """The air moves itself: there and back, to know how much was lost (MacCormack)."""
        c = self.c.reshape(-1, 4)
        x = self.x.reshape(-1, 3)
        k = np.float32(dt / self.h)
        ida, lo, hi, out = (np.empty_like(c) for _ in range(4))

        def uno(a, b):
            medio = self._lee(c, x[a:b] - 0.5 * k * c[a:b, :3])[:, :3]
            ida[a:b], lo[a:b], hi[a:b] = self._lee(c, x[a:b] - k * medio, True)

        def dos(a, b):
            medio = self._lee(c, x[a:b] + 0.5 * k * c[a:b, :3])[:, :3]
            vuelta = self._lee(ida, x[a:b] + k * medio)
            r = ida[a:b] + 0.5 * (c[a:b] - vuelta)
            np.clip(r, lo[a:b], hi[a:b], out=out[a:b])
        self._reparte(uno, len(c))
        self._reparte(dos, len(c))
        # Moving heat neither makes nor loses any, but looking values up does: put it back.
        habia, hay = float(c[:, 3].sum(dtype=float)), float(out[:, 3].sum(dtype=float))
        if habia * hay > 0:
            out[:, 3] *= np.float32(min(1.2, max(0.8, habia / hay)))
        self.c = out.reshape(self.c.shape)

    def _proyecta(self, dt=0.0):
        """Air does not pile up: take out what would. Viscosity goes in the same trip."""
        fs = list(self.hilos.map(lambda j: np.fft.rfftn(self.c[..., j]).astype(np.complex64), range(4 if dt else 3)))
        div = sum(self.k[..., j] * fs[j] for j in range(3)) / self.k2
        gasta = np.exp(-NU * dt * self.k2) if dt else 1.0

        def sale(j):
            f = fs[j] - self.k[..., j] * div if j < 3 else fs[j]
            self.c[..., j] = np.fft.irfftn(f * gasta, self.n, axes=(0, 1, 2))
        list(self.hilos.map(sale, range(len(fs))))

    def paso(self, fuentes=(), dt=PASO):
        self._llevar(dt)
        c = self.c
        for f in fuentes:
            if f.desde <= self.t < f.hasta:
                w = self.disco(f)
                sube = c[..., 3] + np.float32(f.vatios * dt / RHO_CP / self.h ** 3) * w
                # Nothing warms the air past what it is at itself.
                c[..., 3] = np.where(w > 0, np.minimum(sube, max(f.tope, 0)), sube)
        c[..., 2] += np.float32(G * dt / (CUARTO + 273.15)) * c[..., 3]
        viento = self.soplo()
        c[..., :3] += (viento - c[..., :3]) * (1 - self.orilla[..., None]) * 0.5 + viento * np.float32(dt * 1.2) - c[..., :3] * np.float32(dt * 0.05)
        c[..., 3] *= 1 - (1 - self.orilla) * 0.5
        self._proyecta(dt)
        for _ in range(2):
            self._choca()
            self._proyecta()
        self._choca()
        self.t += dt

    def _choca(self):
        s = self.solido[..., None]
        self.c[..., :3] *= 1 - s
        if self.va is not None:
            self.c[..., :3] += s * self.va

    def disco(self, f):
        """Where a source gives its heat: weights that add to one."""
        d = self.lo + self.x * self.h - f.centro
        r = np.hypot(d[..., 0], d[..., 1])
        w = np.clip((max(f.radio, self.h * 0.8) - r) / self.h + 0.5, 0, 1) * np.clip(1.5 - abs(d[..., 2] / self.h - 1), 0, 1) * (1 - self.solido)
        return w / max(w.sum(), 1e-9)

    def pone_solidos(self, dist, va=None):
        """dist: how far each cell is from the nearest solid, negative inside."""
        self.solido = np.clip(0.5 - dist / self.h, 0, 1).astype(np.float32)
        if self.cerrada:
            self.solido[[0, -1]] = 1
            self.solido[:, [0, -1]] = 1
        self.va = va

    def mueve(self, p, dt=PASO):
        """Carry tracers (n, 3) in metres, in place."""
        c = self.c.reshape(-1, 4)
        lo = self.lo.astype(np.float32)

        def uno(a, b):
            q = (p[a:b] - lo) / np.float32(self.h)
            v = self._lee(c, q)[:, :3]
            p[a:b] += np.float32(dt) * self._lee(c, q + np.float32(0.5 * dt / self.h) * v)[:, :3]
        if len(p):
            self._reparte(uno, len(p))

    def grados(self, p):
        return self._lee(self.c.reshape(-1, 4), (p - self.lo.astype(np.float32)) / np.float32(self.h))[:, 3]


def _facil(n):
    """The next size a Fourier transform likes."""
    n = int(n)
    while True:
        m = n
        for q in (2, 3, 5):
            while m % q == 0:
                m //= q
        if m == 1:
            return n
        n += 1


class Estela:
    """What a source lets go, as tracers that the air carries."""

    def __init__(self, fuente, cuantos, semilla=3):
        self.f, self.cuantos = fuente, cuantos            # tracers per second
        self.p = np.zeros((0, 3), np.float32)
        self.m = fuente.gramos / cuantos       # grams in each
        self.rng = np.random.default_rng(semilla)

    def paso(self, aire, dt=PASO):
        aire.mueve(self.p, dt)
        fuera = (self.p < aire.lo + aire.h).any(1) | (self.p > aire.hi - 2 * aire.h).any(1)
        self.p = self.p[~fuera]
        if self.f.gramos and self.f.desde <= aire.t < self.f.hasta:
            n = int(self.cuantos * dt)
            r = np.sqrt((np.arange(n) + self.rng.random(n)) / n) * self.f.radio
            a = self.rng.random(n) * 2 * np.pi
            nuevos = np.stack([r * np.cos(a), r * np.sin(a), self.rng.random(n) * aire.h], 1) + self.f.centro
            nuevos = nuevos.astype(np.float32)
            # Born at any moment of the step, not all at once: no rings.
            c = aire.c.reshape(-1, 4)
            nuevos += (self.rng.random(n) * dt).astype(np.float32)[:, None] * aire._lee(c, ((nuevos - aire.lo) / aire.h).astype(np.float32))[:, :3]
            self.p = np.concatenate([self.p, nuevos])

    def sombra(self, aire, v):
        """(corner, grid): shade per metre, on cells of v metres."""
        m = self.m * self.f.humo.opaca * self.f.humo.queda(aire.grados(self.p))
        return repartir(self.p, m / v ** 3, v)


def repartir(p, m, v):
    ve = m > 0
    p, m = p[ve], m[ve]
    if not len(p):
        return np.zeros(3), np.zeros((2, 2, 2), np.float32)
    lo = p.min(0) - 2 * v
    n = np.ceil((p.max(0) - lo) / v).astype(int) + 3
    q = (p - lo) / v
    i = q.astype(np.int32)
    f = (q - i).astype(np.float32)
    s = np.array([n[1] * n[2], n[2], 1])
    out = np.zeros(int(np.prod(n)))
    for c in range(8):
        o = np.array([c & 1, c >> 1 & 1, c >> 2 & 1])
        w = np.where(o, f, 1 - f).prod(1) * m
        out += np.bincount((i + o) @ s, w, minlength=len(out))
    return lo, out.reshape(n).astype(np.float32)
