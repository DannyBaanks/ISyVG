"""Hair as a system: one format, and gravity decides how it falls.

Nobody places or poses a hair. A `Formato` says what one hair of this coat is
(length, thickness, matter, how it leaves the skin) and three layers follow:

  1. behaviour   each lock is one heavy elastic rod, clamped in the skin.
                 Its bend comes out of its own weight against its own stiffness
  2. relation    locks lean on the skin, on the hair below them and on the table
  3. drawing     strands are read off the solved locks. How many, and how
                 thick, depends on the size of a pixel and changes nothing above

Lengths in metres, matter in SI. Like matter.js in ISyWorld, `seguro` names the
values that come from a source; the rest are estimates that look right.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

G = 9.81
NODOS = 12          # segments of a lock

# densidad kg/m³ and joven Pa (Young's modulus) of what the hair is made of.
# Keratin: about 1.3 g/cm³ and 3 to 5 GPa, dry (hair and wool literature).
FIBRAS = {"queratina": {"densidad": 1310.0, "joven": 3.8e9, "seguro": ["densidad", "joven"]}}


@dataclass(frozen=True)
class Formato:
    """What one hair of a coat is. A whole coat is this plus a surface."""
    largo: float = 0.02         # m
    grosor: float = 42e-6       # m, across, at the root
    peso: float = 1.0           # times its natural weight: damp or loaded hair is above 1
    fibra: str = "queratina"
    inclina: float = 42.0       # degrees away from straight up, along the growth
    por_cm2: float = 900.0      # hairs that hold each other up
    varia: float = 0.16         # spread of the length
    mechon: float = 0.7        # how much a lock gathers towards its tip, 0 to 1
    suelto: float = 0.2         # how far a strand strays from its lock, in widths of it

    def caida(self, largo=None):
        """Weight against stiffness, one number: under 1 it holds, over 10 it hangs."""
        f = FIBRAS[self.fibra]
        return 16 * f["densidad"] * G * self.peso * (self.largo if largo is None else largo) ** 3 / (f["joven"] * self.grosor ** 2)

    def aplastado(self, largo=None):
        """Thickness of the coat when its hairs lie on each other."""
        largo = self.largo if largo is None else largo
        solid = self.por_cm2 * 1e4 * np.pi * self.grosor ** 2 / 4 * largo
        return np.minimum(solid / 0.06, largo * 0.45)

    def ancho(self, largo=None):
        """How wide a lock is: long hair gathers in bigger ones."""
        return 0.0015 + 0.055 * (self.largo if largo is None else largo)

    def con(self, **k):
        return replace(self, **k)


# ------------------------------------------------------------------ surface
def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def normales(verts, caras):
    """One normal per place: vertices of a lathe that meet at its axis share theirs."""
    tris = np.concatenate([caras[:, [0, 1, 2]], caras[:, [0, 2, 3]]])
    c = np.cross(verts[tris[:, 1]] - verts[tris[:, 0]], verts[tris[:, 2]] - verts[tris[:, 0]])
    _, same = np.unique(np.round(verts, 4) + 0.0, axis=0, return_inverse=True)
    same = same.ravel()
    n = np.zeros((same.max() + 1, 3))
    for k in range(3):
        np.add.at(n, same[tris[:, k]], c)
    return _unit(n)[same]


def sembrar(verts, caras, n, rng, norm=None, peso=None):
    """n points spread over a surface, evenly or by a weight per vertex, with their normals."""
    norm = normales(verts, caras) if norm is None else norm
    tris = np.concatenate([caras[:, [0, 1, 2]], caras[:, [0, 2, 3]]])
    a, b, c = (verts[tris[:, k]] for k in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    if peso is not None:
        area = area * peso[tris].mean(1)
    cum = np.cumsum(area)
    pick = np.searchsorted(cum, (np.arange(n) + rng.random(n)) / n * cum[-1]).clip(0, len(tris) - 1)
    u, v = rng.random(n), rng.random(n)
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    w = np.stack([1 - u - v, u, v], 1)[..., None]
    return (verts[tris[pick]] * w).sum(1), _unit((norm[tris[pick]] * w).sum(1))


def area(verts, caras):
    tris = np.concatenate([caras[:, [0, 1, 2]], caras[:, [0, 2, 3]]])
    a, b, c = (verts[tris[:, k]] for k in range(3))
    return float(np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2)


class Campo:
    """Distance to closed skins on a grid: negative inside. Several skins join."""

    def __init__(self, pieles, margen, res=56):
        todo = np.concatenate([v for v, _ in pieles])
        self.lo, hi = todo.min(0) - margen, todo.max(0) + margen
        self.paso = float((hi - self.lo).max() / (res - 1))
        self.n = np.ceil((hi - self.lo) / self.paso).astype(int) + 1
        ejes = np.meshgrid(*(np.arange(k) for k in self.n), indexing="ij")
        x = np.stack(ejes, -1) * self.paso + self.lo
        self.d = np.full(tuple(self.n), 1e9)
        for v, f in pieles:
            self.d = np.minimum(self.d, self._una(v, f, x))
        self.g = np.stack(np.gradient(self.d, self.paso), -1)

    @classmethod
    def de(cls, valores, lo, paso):
        """From distances already known on a grid."""
        c = cls.__new__(cls)
        c.lo, c.paso, c.n, c.d = np.array(lo, float), float(paso), np.array(valores.shape), valores
        c.g = np.stack(np.gradient(valores, paso), -1).astype(np.float32)
        return c

    def _una(self, v, f, x):
        rng = np.random.default_rng(5)
        p, n = sembrar(v, f, int(min(60000, max(4000, 6 * area(v, f) / self.paso ** 2))), rng)
        near = np.full(tuple(self.n), -1)
        c = np.round((p - self.lo) / self.paso).astype(int).clip(0, self.n - 1)
        near[tuple(c.T)] = np.arange(len(p))
        best = np.where(near >= 0, np.linalg.norm(x - p[near], axis=-1), 1e9)
        jump = int(2 ** np.ceil(np.log2(self.n.max() / 2)))
        while jump:                      # jump flooding: each cell learns its closest skin point
            for dx in (-jump, 0, jump):
                for dy in (-jump, 0, jump):
                    for dz in (-jump, 0, jump):
                        if dx == dy == dz == 0:
                            continue
                        i, j, k = ((np.arange(m) + s).clip(0, m - 1) for m, s in zip(self.n, (dx, dy, dz)))
                        cand = near[np.ix_(i, j, k)]
                        d = np.where(cand >= 0, np.linalg.norm(x - p[cand], axis=-1), 1e9)
                        won = d < best
                        near[won], best[won] = cand[won], d[won]
            jump //= 2
        side = ((x - p[near]) * n[near]).sum(-1)
        return np.where(best < 2 * self.paso, side, np.copysign(best, side))

    def mira(self, x):
        """(distance, direction out) at points of any shape (..., 3)."""
        q = ((x - self.lo) / self.paso).clip(0, self.n - 1.001)
        i = q.astype(int)
        t = q - i
        salto = np.array([self.n[1] * self.n[2], self.n[2], 1])
        base, ds, gs = i @ salto, self.d.ravel(), self.g.reshape(-1, 3)
        tx, ty, tz = ((1 - t[..., k], t[..., k]) for k in range(3))
        d, g = 0.0, 0.0
        for c in range(8):
            o = c & 1, c >> 1 & 1, c >> 2 & 1
            w = tx[o[0]] * ty[o[1]] * tz[o[2]]
            at = base + salto @ o
            d = d + w * ds.take(at)
            g = g + w[..., None] * gs.take(at, 0)
        return d, _unit(g)


def hondura(pieles, f: Formato):
    """How deep under its outline a coat of this hair leaves the skin."""
    alza = f.largo * np.cos(np.radians(f.inclina)) / (1 + f.caida() / 6) + f.aplastado() * 0.5
    return float(min([alza, *(np.ptp(v, axis=0).min() * 0.17 for v, _ in pieles)]))


def bajo_el_pelo(pieles, f: Formato, suelo=0.0):
    """Where the skin goes so that skin and hair together measure what the bare shape did.

    Returns the shapes and how deep under them the skin is. Its weight presses
    the hair below, so the skin sits lower on that side: the shape is stretched
    and moved down by what the pressed hair does not fill.
    """
    todo = np.concatenate([v for v, _ in pieles])
    hondo = hondura(pieles, f)
    baja = hondo - min(f.aplastado() * 0.6 + 0.0006, hondo)
    k = 1 + baja / (todo[:, 2].max() - suelo)
    return [(np.column_stack([v[:, :2], suelo + (v[:, 2] - suelo) * k - baja]), c) for v, c in pieles], hondo


# ---------------------------------------------------------------- behaviour
def _varilla():
    """Bending of one rod and the difference between its nodes, in lengths of the rod."""
    N, h = NODOS, 1 / NODOS
    # Nodes 1..N are free, node 0 is the root and the clamp counts as half a node.
    K = np.zeros((N, N))
    K[0, 0] += 2 / h ** 3
    for i in range(1, N):
        row = np.zeros(N + 1)
        row[i - 1:i + 2] = 1, -2, 1
        K += np.outer(row[1:], row[1:]) / h ** 3
    load = np.full(N, h)
    load[-1] = h / 2
    return K, np.eye(N) - np.eye(N, k=-1), load


def _firmeza(gamma, toca):
    """How hard the solver holds each segment to its length, and a node out of what it touches."""
    # Touching is soft: a coat gives a little.
    return (1.5 + 3 * gamma)[:, None, None] * (6 if toca else 1), (30 + 12 * gamma)[:, None, None] * bool(toca)


def colgar(sale, gamma, topes=None, vueltas=260):
    """The rest shape of heavy elastic rods clamped at the origin.

    sale (n, 3): direction each one leaves the skin. gamma (n,): Formato.caida.
    topes(q) -> (planes, height): what each node may not enter, as the plane it
    has in front: planes . q >= height. Everything is measured in lengths of the
    rod. Returns (n, NODOS + 1, 3).

    Minimises bending minus work of the weight with every segment keeping its
    length: a linear solve per rod, then each rule put back (ADMM).
    """
    N, h = NODOS, 1 / NODOS
    n = len(sale)
    gamma = np.broadcast_to(np.asarray(gamma, float), (n,))
    K, D, load = _varilla()
    mu, nu = _firmeza(gamma, topes)
    inv = np.linalg.inv(K + mu / h * (D.T @ D) + nu * np.eye(N))
    f = np.zeros((n, N, 3))
    f[..., 2] = -gamma[:, None] * load
    f[:, 0] += 2 / h ** 2 * sale
    # Start already falling: a heavy rod that begins straight up would balance there.
    lado = sale + (1e-3, 0, 0)
    lado = _unit(lado * (1, 1, 0))
    s = np.arange(N)[None, :, None] * h
    z = h * _unit(sale[:, None] + np.minimum(gamma / 6, 1)[:, None, None] * s * 3 * (lado[:, None] - (0, 0, 0.8)))
    q, u = np.cumsum(z, 1), np.zeros((n, N, 3))
    w = q
    for k in range(vueltas):
        q = inv @ (f + mu / h * (D.T @ (z - u)) + nu * w)
        e = D @ q
        z = h * _unit(e + u)
        u = u + e - z
        if topes:
            if k % 8 == 0:
                plano, alto = topes(q)
            w = q + np.maximum(alto - (q * plano).sum(-1), 0)[..., None] * plano
    return _recta(np.concatenate([np.zeros((n, 1, 3)), q], 1), h, topes)


def _recta(q, h, topes):
    """Every segment exactly its length, and out of the way."""
    for _ in range(4 if topes else 1):
        out = [q[:, 0]]
        for i in range(1, q.shape[1]):
            out.append(out[-1] + h * _unit(q[:, i] - out[-1]))
        q = np.stack(out, 1)
        if topes:
            plano, alto = topes(q[:, 1:])
            q[:, 1:] += np.maximum(alto - (q[:, 1:] * plano).sum(-1), 0)[..., None] * plano
    return q


# ----------------------------------------------------------------- the coat
@dataclass
class Reglas:
    """What changes from place to place on one body; the format of hair does not."""
    largo: np.ndarray       # (n,) metres
    inclina: np.ndarray     # (n,) degrees from straight up
    mechon: np.ndarray      # (n,)
    puebla: np.ndarray      # (n,) 0 bald, 1 full
    crece: np.ndarray       # (n, 3) the way it grows; short where ways meet, and there it stands


def parejo(f: Formato, crece):
    """The same everywhere."""
    def reglas(x):
        one = np.ones(len(x))
        return Reglas(one * f.largo, one * f.inclina, one * f.mechon, one, np.broadcast_to(np.array(crece, float), x.shape))
    return reglas


@dataclass
class Pelaje:
    """Solved locks. This is the behaviour; nothing here knows about pixels."""
    formato: Formato
    raiz: np.ndarray        # (n, 3)
    normal: np.ndarray      # (n, 3)
    largo: np.ndarray       # (n,)
    forma: np.ndarray       # (n, NODOS + 1, 3), metres from the root
    pieles: list            # the shapes it covers, and
    hondo: float            # how deep under them the skin is
    campo: Campo            # distance to that skin
    reglas: object          # points -> Reglas
    sale: np.ndarray | None = None   # (n, 3) direction each lock leaves the skin, and
    pila: np.ndarray | None = None   # (n,) how high it lies on the hair below it

    @property
    def radio(self):
        """How far it can reach from the middle of the body."""
        return float((np.linalg.norm(self.raiz, axis=1) + self.largo).max())

    def solo(self, i):
        """The locks i of it."""
        return replace(self, **{k: getattr(self, k)[i] for k in ("raiz", "normal", "largo", "forma", "sale", "pila")})

    def trozos(self, n):
        """The same coat in bunches of about n locks, in order: (which, coat). Only to move them: they cannot be drawn."""
        for i in np.array_split(np.arange(len(self.largo)), max(1, round(len(self.largo) / n))):
            yield i, replace(self.solo(i), pieles=[], reglas=None)


def _ondas(x, escala, rng, n=7):
    """A smooth random direction that changes over `escala` metres."""
    k = _unit(rng.normal(size=(n, 3))) * (2 * np.pi / escala) * rng.uniform(0.6, 1.5, (n, 1))
    return (np.sin(x @ k.T + rng.uniform(0, 2 * np.pi, n))[..., None] * rng.normal(size=(n, 3))).sum(-2) / np.sqrt(n)


def crecer(normal, raiz, r: Reglas, rng):
    """Where each hair leaves the skin: up from it, leaning along the growth."""
    t = r.crece - (r.crece * normal).sum(-1, keepdims=True) * normal
    size = np.ptp(raiz, axis=0).max()
    fuerza = np.minimum(1, np.linalg.norm(t, axis=-1, keepdims=True) * 2)   # at a whorl it stands
    t = _unit(t) * fuerza + 0.2 * _ondas(raiz, size * 0.7, rng)
    t = _unit(t - (t * normal).sum(-1, keepdims=True) * normal)
    a = np.radians((r.inclina + rng.normal(0, 7, len(raiz)))[:, None] * (0.35 + 0.65 * fuerza))
    return _unit(normal * np.cos(a) + t * np.sin(a) + rng.normal(0, 0.05, normal.shape))


def _raices(pieles, campo, hondo, reglas, cuantas, rng):
    """Roots on the skin, `cuantas(largo)` per square metre. Not where one shape hides in another."""
    x = []
    for v, c in pieles:
        r = reglas(v)
        peso = cuantas(r.largo) * r.puebla
        tris = np.concatenate([c[:, [0, 1, 2]], c[:, [0, 2, 3]]])
        a = np.linalg.norm(np.cross(v[tris[:, 1]] - v[tris[:, 0]], v[tris[:, 2]] - v[tris[:, 0]]), axis=1) / 2
        x.append(sembrar(v, c, max(60, int((a * peso[tris].mean(1)).sum())), rng, peso=peso)[0])
    x = np.concatenate(x)
    x = x[campo.mira(x)[0] > hondo - campo.paso * 0.6]
    for _ in range(4):
        d, n = campo.mira(x)
        x = x - d[:, None] * n
    return x, campo.mira(x)[1]


def estorbos(x, q, largo, pila, d, g, otros):
    """The closest thing each node has in front, as a plane in lengths of its lock.

    x: nodes, q: the same from the root in lengths. d, g: distance to the skin
    and the way out of it. otros: what else is there, x -> (distance, way out).
    """
    sube = np.minimum(1, np.arange(1, NODOS + 1) / NODOS * 1.5)[None]
    pila = pila[:, None]
    piso = 0.0004 + pila * sube
    mira = [o(x) for o in otros]
    hueco = np.ones(d.shape)      # how much room is left between the skin and what presses on it
    for e, m in mira:
        hueco = np.where((g * m).sum(-1) < -0.2, np.minimum(hueco, np.maximum(d + e, 0)), hueco)
    lejos = d - np.minimum(piso, 0.4 * hueco)
    for e, m in mira:
        e = e - np.minimum(0.0003 + 0.12 * pila, 0.4 * hueco)
        gana = e < lejos
        lejos, g = np.where(gana, e, lejos), np.where(gana[..., None], m, g)
    return g, (q * g).sum(-1) - lejos / largo[:, None]


def pelaje(pieles, formato: Formato, hondo=0.0, crece=(0.15, -0.55, -1.0), semilla=0, suelo=0.0, campo=None, reglas=None) -> Pelaje:
    """Cover closed skins [(verts, caras)] with one format of hair and let it fall.

    `reglas`: where on the body it is longer, flatter or grows another way.
    """
    rng = np.random.default_rng(semilla)
    reglas = reglas or parejo(formato, crece)
    if campo is None:
        campo = Campo(pieles, formato.largo * 1.05)
        campo.d += hondo
    raiz, normal = _raices(pieles, campo, hondo, reglas, lambda x: 1 / formato.ancho(x) ** 2, rng)
    n = len(raiz)
    r = reglas(raiz)
    largo = r.largo * np.clip(rng.normal(1, formato.varia, n), 0.55, 1.35)
    sale = crecer(normal, raiz, r, rng)
    # Hair lies on hair: each lock has a place in the pile, from the skin to its top.
    pila = rng.random(n) * formato.aplastado(r.largo)
    mesa = lambda x: (x[..., 2] - suelo, np.array([0.0, 0.0, 1.0]))

    def topes(q):
        x = raiz[:, None] + q * largo[:, None, None]
        return estorbos(x, q, largo, pila, *campo.mira(x), [mesa])
    forma = colgar(sale, formato.caida(largo), topes) * largo[:, None, None]
    return Pelaje(formato, raiz, normal, largo, forma, pieles, hondo, campo, reglas, sale, pila)


# ----------------------------------------------------------------- drawing
@dataclass
class Hebras:
    puntos: np.ndarray     # (n, k, 3)
    radio: np.ndarray      # (n, k)
    tono: np.ndarray       # (n,) 0 to 1, one shade per strand
    tinte: np.ndarray | None = None   # (n, 3) linear colour, when the coat has more than one


def _cercanos(a, na, b, nb, k, peso):
    """The k closest of b for every a, telling both sides of a thin part apart."""
    A, B = (np.hstack([p, n * peso]).astype(np.float32) for p, n in ((a, na), (b, nb)))
    lado = max(0.02, np.ptp(b, axis=0).max() / 24)
    cel = np.floor((a - b.min(0)) / lado).astype(int)
    orden = np.lexsort(cel.T)
    cortes = np.flatnonzero(np.any(np.diff(cel[orden], axis=0), axis=1)) + 1
    out = np.empty((len(a), k), int)
    for grupo in np.split(orden, cortes):
        lo, hi = a[grupo].min(0), a[grupo].max(0)
        for aire in (0.006, 0.03, 9.0):         # who is around this corner, looking further if few
            cerca = np.flatnonzero(((b > lo - aire) & (b < hi + aire)).all(1))
            if len(cerca) >= 4 * k or aire == 9.0:
                break
        Bk = B[cerca]
        bb = (Bk * Bk).sum(1)
        for i in range(0, len(grupo), 4096):
            g = grupo[i:i + 4096]
            d = bb - 2 * A[g] @ Bk.T
            near = np.argpartition(d, k, axis=1)[:, :k] if len(cerca) > k else np.tile(np.arange(k) % len(cerca), (len(g), 1))
            out[g] = cerca[np.take_along_axis(near, np.argsort(np.take_along_axis(d, near, 1), axis=1), 1)]
    return out


@dataclass
class Peinado:
    """Which strands a coat is drawn with. Chosen once: in a video every frame moves the same ones."""
    abrigo: Pelaje
    raiz: np.ndarray       # (n, 3)
    normal: np.ndarray
    near: np.ndarray       # (n, 3) the locks around each strand, its own first, and
    w: np.ndarray          # (n, 3) how much it takes from each
    m: np.ndarray          # (n, k, 1) how far it has gathered into its own lock
    aparta: np.ndarray     # (n, k, 3) its stray from there
    corte: np.ndarray      # (n,) where it is cut
    grueso: float
    radio: np.ndarray
    tono: np.ndarray

    def hebras(self, forma=None, giro=None, va=None, toca=(), pose=None) -> Hebras:
        """The strands for the shape its locks have now, on a body turned and moved.

        pose: instead of giro and va, one for each strand. toca: what the hair rests on, x -> (distance, way out).
        """
        p, near, s = self.abrigo, self.near, np.linspace(0, 1, NODOS + 1)
        forma = p.forma if forma is None else forma
        own = near[:, 0]
        blend = np.einsum("nk,nkij->nij", self.w, forma[near])
        lock = p.raiz[own][:, None] + forma[own]
        pts = (self.raiz[:, None] + blend) * (1 - self.m) + lock * self.m + self.aparta
        # Cut to its own length.
        at = np.minimum(self.corte, 1)[:, None] * s[None] * NODOS
        i = np.minimum(at.astype(int), NODOS - 1)
        t = (at - i)[..., None]
        row = np.arange(len(pts))[:, None]
        pts = pts[row, i] * (1 - t) + pts[row, i + 1] * t
        d, g = p.campo.mira(pts)
        pts += np.maximum(0.0002 - d, 0)[..., None] * g
        pts[:, 0] = self.raiz - self.normal * 0.0003
        if giro is not None:
            pts = pts @ giro.T + va
        if pose is not None:
            pts = pose.lleva(pts)
        for o in toca:
            d, g = o(pts)
            pts += np.maximum(self.grueso - d, 0)[..., None] * g
        return Hebras(pts.astype(np.float32), self.radio, self.tono)


def dibujar(p: Pelaje, pixel=0.0004, tope=260_000, semilla=1, suelo=0.0, cubre=7.0) -> Hebras:
    """Strands for a still picture."""
    return peinar(p, pixel, tope, semilla, cubre).hebras(toca=[lambda x: (x[..., 2] - suelo, np.array([0.0, 0.0, 1.0]))])


def peinar(p: Pelaje, pixel=0.0004, tope=260_000, semilla=1, cubre=7.0) -> Peinado:
    """Choose the strands. `pixel`: metres a pixel covers at the coat.

    Fewer and thicker from afar, more and finer up close; the locks are the same.
    `cubre`: layers of strand over each point of skin.
    """
    f = p.formato
    rng = np.random.default_rng(semilla)
    radio = max(f.grosor / 2, pixel * 0.13)
    cuantas = lambda x: cubre / (np.maximum(x, 1e-3) * 0.7 * 2 * radio)
    n = 0.0
    for v, c in p.pieles:
        r = p.reglas(v)
        tris = np.concatenate([c[:, [0, 1, 2]], c[:, [0, 2, 3]]])
        a = np.linalg.norm(np.cross(v[tris[:, 1]] - v[tris[:, 0]], v[tris[:, 2]] - v[tris[:, 0]]), axis=1) / 2
        n += (a * (cuantas(r.largo) * r.puebla)[tris].mean(1)).sum()
    if n > tope:
        radio *= n / tope       # cuantas() follows: as many layers, with thicker strands
    raiz, normal = _raices(p.pieles, p.campo, p.hondo, p.reglas, cuantas, rng)
    n = len(raiz)
    r = p.reglas(raiz)
    s = np.linspace(0, 1, NODOS + 1)
    ancho = f.ancho(r.largo)[:, None]
    near = _cercanos(raiz, normal, p.raiz, p.normal, 3, float(np.median(ancho)) * 3)
    w = 1 / (np.linalg.norm(raiz[:, None] - p.raiz[near], axis=2) + ancho * 0.25)
    w /= w.sum(1, keepdims=True)
    own = near[:, 0]
    # A third are the short soft hairs underneath: the same shape, cut sooner.
    borra = rng.random(n) < 0.4
    corte = np.where(borra, rng.uniform(0.3, 0.7, n), np.clip(rng.normal(0.95, 0.08, n), 0.7, 1.15))
    m = (r.mechon * np.where(borra, rng.uniform(0, 0.5, n), rng.uniform(0.6, 1.1, n))).clip(0, 0.95)[:, None] * s[None] ** 1.4
    # Smaller locks inside each lock: strands share their stray in little groups.
    grupo = own * 5 + rng.integers(0, 5, n)
    stray = rng.normal(size=(len(p.raiz) * 5, 3))[grupo] * 1.3 + rng.normal(size=(n, 3)) * 0.7
    bend = rng.normal(size=(n, 3))
    aparta = f.suelto * ancho[..., None] * (stray[:, None] * s[None, :, None] ** 1.3 + 0.55 * bend[:, None] * np.sin(s * np.pi * 1.6)[None, :, None] * s[None, :, None])
    taper = np.interp(s, [0, 0.12, 0.55, 1], [0.75, 1, 0.9, 0.18])
    tono = np.clip(0.5 + 0.17 * rng.normal(size=len(p.raiz))[own] + 0.16 * rng.normal(size=n), 0, 1)
    return Peinado(p, raiz, normal, near, w, m[..., None], aparta, corte, radio,
                   (radio * taper[None] * rng.uniform(0.75, 1.15, n)[:, None]).astype(np.float32), tono.astype(np.float32))
