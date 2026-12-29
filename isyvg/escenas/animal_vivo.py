"""An animal that moves: joints for its bones, and reasons to use them.

Nobody poses a frame. The body is the one of animal.py and three layers follow:

  1. joints      each one is a point to turn around and how much every place of
                 the skin turns with it. Skin, hair and eyes all read the same
  2. muscles     a joint is pulled to where it should be by a damped spring, so
                 it speeds up, arrives and stops like something with weight
  3. attention   what moves catches the eye and what hits makes a noise. The
                 eyes go first, the head follows, the ears turn to the noise and
                 the tail says how interested it is

So a cat follows an orange that rolls by because the orange rolls by. Speeds and
angles are estimates by eye, not measurements.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import animal, pelo, pelo_vivo
from .animal import OJO, _ojo, _oreja, _paso
from .pelo import _unit
from .pelo_vivo import HZ, Pose

# ------------------------------------------------------------------- joints
OREJA = np.array([2.8, -2.9, 27.3]), _unit(np.array([1.5, 0.1, 4.7]))     # its base and its axis, cm
COLA = [h.a for h in animal.gato_sentado() if h.zona == "cola"]
JUNTAS = {"cuello": (0, -0.6, 17.5), "cabeza": (0, -2.4, 22.2), "oreja_i": tuple(OREJA[0] * (-1, 1, 1)), "oreja_d": tuple(OREJA[0])} | {
    f"cola{i}": p for i, p in enumerate(COLA)}       # from the root out
NOMBRES = list(JUNTAS)
PIVOTE = np.array(list(JUNTAS.values()), float)
N_COLA = len(COLA)


def _gira(vec, s):
    """Turns of a share s (n,) of one turn, given as axis times angle: (n, 3, 3)."""
    a = np.linalg.norm(vec)
    if a < 1e-9:
        return None
    x, y, z = vec / a
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    t = (np.asarray(s) * a)[..., None, None]
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * (K @ K)


@dataclass
class Poses(Pose):
    """A pose for each lock instead of one for the whole body. x is (n, 3) or (n, k, 3)."""
    base: Pose = field(default_factory=Pose)

    def cuerpo(self):
        return self.base

    def gira(self, x):
        return (x[:, None] @ self.giro.transpose(0, 2, 1))[:, 0] if x.ndim == 2 else x @ self.giro.transpose(0, 2, 1)

    def desgira(self, x):
        return (x[:, None] @ self.giro)[:, 0] if x.ndim == 2 else x @ self.giro

    def lleva(self, x):
        return self.gira(x) + (self.va if x.ndim == 2 else self.va[:, None])

    def trae(self, x):
        return self.desgira(x - (self.va if x.ndim == 2 else self.va[:, None]))


@dataclass
class Postura:
    """What the body does at one instant. Turns in the animal's own axes, as axis times angle."""
    giros: np.ndarray            # (joints, 3)
    aire: float = 0.0            # how full its chest is, -1 to 1
    ojos: tuple = (0.0, 0.0)     # where they look from straight ahead of the head: to its left, up
    cierra: float = 0.0          # eyelids, 0 open and 1 closed

    def igual(self, o):
        return abs(self.giros - o.giros).max() < 2e-4 and abs(self.aire - o.aire) < 0.02 and abs(np.subtract(self.ojos, o.ojos)).max() < 1e-3 and abs(self.cierra - o.cierra) < 0.01


@dataclass
class Amarre:
    """How places of the resting body follow its joints. Metres, standing at the origin."""
    x: np.ndarray                # (n, 3)
    parte: np.ndarray            # (n, joints) share of each turn it takes
    sopla: np.ndarray            # (n, 3) where a full breath takes it
    escala: float                # metres per cm of the drawing

    def __getitem__(self, i):
        return Amarre(self.x[i], self.parte[i], self.sopla[i], self.escala)

    def pose(self, p: Postura, base: Pose | None = None) -> Poses:
        y, R = self.x + p.aire * self.sopla, np.broadcast_to(np.eye(3), (len(self.x), 3, 3))
        for j in range(len(NOMBRES) - 1, -1, -1):       # the tip first: its joints ride on the next ones
            if not self.parte[:, j].any() or (T := _gira(p.giros[j], self.parte[:, j])) is None:
                continue
            c = PIVOTE[j] * self.escala
            y, R = c + (T @ (y - c)[..., None])[..., 0], T @ R
        base = base or Pose()
        R = base.giro @ R
        return Poses(R, base.lleva(y) - (R @ self.x[..., None])[..., 0], base)


def amarrar(a: animal.Animal, x, escala) -> Amarre:
    """Read from the body how each place of it (metres) follows the joints."""
    c = x / escala
    w, _ = a.pesos(c)
    zona = {k: w[:, i] for i, k in enumerate(a.zonas)}
    parte = np.zeros((len(x), len(NOMBRES)))
    if zona["cola"].min() < 0.99:
        # The neck turns little by little along itself; the whole face, chin included, turns as one.
        u = c @ np.array([0, -0.35, 0.94])
        torso = 1 - _paso(zona["brazo"] + zona["pata"], 0.2, 0.8)
        parte[:, 0], parte[:, 1] = _paso(u, 16.0, 20.5) * torso, _paso(u, 18.8, 21.8) * torso
        for j, s in ((2, -1), (3, 1)):
            t = (c * (s, 1, 1) - OREJA[0]) @ OREJA[1]
            cerca = 1 - _paso(_oreja(c, s)[0], 0.1, 0.9)
            parte[:, j] = _paso(t, -0.4, 1.8) * cerca * (c[:, 0] * s > 0)
    else:
        largo, mejor, arco = 0.0, np.full(len(c), 1e9), np.zeros(len(c))
        largos = []
        for h in a.huesos:
            p, q = np.array(h.a), np.array(h.b)
            L = np.linalg.norm(q - p)
            t = (c - p) @ (q - p) / L ** 2
            d = np.linalg.norm(c - p - t.clip(0, 1)[:, None] * (q - p), axis=1)
            va = largo + t.clip(0, 1) * L
            arco, mejor = np.where(d < mejor, va, arco), np.minimum(d, mejor)
            largos.append(largo)
            largo += L
        for i, l in enumerate(largos):
            parte[:, 4 + i] = _paso(arco, l - 1.4, l + 1.4)
    # A breath opens the ribs to the sides and the belly a little to the front.
    tronco = sum(zona[k] for k in ("lomo", "costado", "panza", "pecho", "anca", "cuello"))
    fuera = c * (1, 0.55, 0) - np.array([0, 0.3, 0])
    sopla = _unit(fuera) * (0.16 * tronco * _paso(c[:, 2], 3.0, 9.0) * (1 - _paso(c[:, 2], 13.0, 19.0)))[:, None]
    return Amarre(x, parte, sopla * escala, escala)


# ------------------------------------------------------- muscles, attention
class Musculo:
    """A damped spring towards where it should be, w its quickness in 1/s."""

    def __init__(self, n, w, roce=1.0, tope=30.0):
        self.x, self.v, self.w, self.roce, self.tope = np.zeros(n), np.zeros(n), w, roce, tope

    def paso(self, meta, dt):
        self.v = self.v + dt * (self.w ** 2 * (np.asarray(meta, float) - self.x) - 2 * self.roce * self.w * self.v)
        self.v = np.clip(self.v, -self.tope, self.tope)
        self.x = self.x + dt * self.v
        return self.x


G = np.pi / 180
REACCION = 0.11          # s from something happening to the body answering
ADELANTA = 0.2           # s ahead that it looks when something keeps going
RECUERDA = 0.8           # s that something keeps its interest after it stops
CABEZA = np.array([62, 30, 34]) * G      # as far as neck and head go: to a side, up, down
OJOS = np.array([24, 16]) * G            # as far as the eyes go
MARCO = 0.4              # share of the head's turn that the neck takes


def _rumbo(p):
    """Angles to look at a place seen from the eyes, both from straight ahead (-y): left, up."""
    return np.array([np.arctan2(p[0], -p[1]), np.arctan2(p[2], np.hypot(p[0], p[1]))])


def _voltea(lado, sube, ladea=0.0):
    """That look as one turn, axis times angle."""
    R = _gira(np.array([0, 0, 1.0]), np.array([lado]))
    R = np.eye(3) if R is None else R[0]
    for eje, a in ((np.array([-1.0, 0, 0]), sube), (np.array([0, 1.0, 0]), ladea)):
        T = _gira(eje, np.array([a]))
        R = R if T is None else R @ T[0]
    return _vector(R)


def _vector(R):
    a = np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))
    if a < 1e-7:
        return np.zeros(3)
    return np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) * a / (2 * np.sin(a))


def vivir(alto, base: Pose, pasos, ruidos=(), semilla=0):
    """What a cat does while things happen around it: a Postura per step of HZ.

    pasos: at each step {name: (place, speed)} of what is around it. ruidos:
    (second, place, strength 0 to 1) of what hit something.
    """
    dt, k = 1 / HZ, alto / 32.3
    rng = np.random.default_rng(semilla)
    ojos = np.array([0, -4.5, 25.5]) * k
    cerca = lambda p: _rumbo(base.trae(np.asarray(p, float)) - ojos)
    tarda = round(REACCION * HZ)
    interes, foco = {}, None
    mira, cuello, vista = Musculo(2, 26.0), Musculo(3, 12.0, tope=5.5), Musculo(2, 42.0, tope=12.0)
    oido, cola, punta = Musculo(4, 20.0), Musculo(N_COLA, 11.0, 0.8), Musculo(1, 7.0)
    animo, fase = 0.12, rng.uniform(0, 2 * np.pi)
    dudas, ondas = rng.uniform(0, 2 * np.pi, 6), np.array([0.13, 0.29, 0.21, 0.37, 0.17, 0.41])
    parpadea, tic = rng.uniform(1.4, 2.6), (rng.uniform(0.8, 2.0), rng.integers(2))
    oye, cuando = np.zeros(2), -9.0
    out = []
    for n in range(-HZ, len(pasos)):          # it was already breathing before anybody looked
        t = n * dt
        visto = pasos[max(n - tarda, 0)] if pasos else {}
        # --- what is worth looking at: what moves, and for a while what just did
        for q, (p, v) in visto.items():
            nuevo = min(1.0, float(np.linalg.norm(v)) / 0.35) if n > tarda else 0.0
            interes[q] = max(nuevo, interes.get(q, 0.0) * np.exp(-dt / RECUERDA))
        for s, lugar, fuerza in ruidos:
            if s + REACCION <= t < s + REACCION + dt:
                oye, cuando = cerca(lugar), t
                animo = min(1.0, animo + 0.4 * fuerza)
        if interes:
            mejor = max(interes, key=lambda q: interes[q] + 0.2 * (q == foco))
            foco = mejor if interes[mejor] > 0.12 else None
        duda = np.sin(2 * np.pi * ondas * t + dudas)
        if foco is None:
            meta = np.array([9 * duda[0] + 5 * duda[1], 3 * duda[2]]) * G
        else:
            meta = cerca(visto[foco][0] + visto[foco][1] * ADELANTA * (1, 1, 0) * (n > tarda)) + np.array([duda[1], duda[3]]) * 2.0 * G
        animo += dt / 0.8 * (max(0.12, 0.9 * interes.get(foco, 0.0)) - animo)
        # --- eyes first, and the head brings them back to their middle
        quiere = mira.paso(meta, dt)
        cab = np.array([np.clip(quiere[0] * 0.92, -CABEZA[0], CABEZA[0]), np.clip(quiere[1] * 0.85, -CABEZA[2], CABEZA[1])])
        lado, sube, ladea = cuello.paso([*cab, 0.10 * cab[0]], dt)
        fijo = vista.paso(np.clip(meta - (lado, sube), -OJOS, OJOS), dt)
        # --- ears: to the noise, and back to what it is looking at
        atento = np.exp(-max(t - cuando, 0) / 0.9)
        hacia = np.clip((oye[0] - lado) * 0.6, -38 * G, 38 * G) * atento
        sacude = np.zeros(2)
        if 0 <= t - tic[0] < 0.16:
            sacude[tic[1]] = 26 * G * np.sin(np.pi * (t - tic[0]) / 0.16) * (1 if tic[1] else -1)
        elif t > tic[0] + 0.16:
            tic = (t + rng.uniform(1.6, 4.0), rng.integers(2))
        giro = 5 * G * duda[4:6] + hacia + sacude
        echa = 7 * G * animo * np.ones(2)
        ore = oido.paso([*giro, *echa], dt)
        # --- tail: a wave that runs to the tip, wider and faster the more it cares
        fase += 2 * np.pi * (0.32 + 0.55 * animo) * dt
        i = np.arange(N_COLA)
        perfil = np.array([0.0, 0.15, 0.5, 0.8, 1.0, 1.15, 1.3])[:N_COLA]
        barre = cola.paso((3.0 + 12.0 * animo) * G * perfil * (0.9 + np.sin(fase - 0.75 * i)), dt)
        alza = punta.paso([(6 + 16 * animo) * G * max(0.0, np.sin(fase - 2.6)) ** 1.5], dt)[0]
        giros = np.zeros((len(NOMBRES), 3))
        giros[0], giros[1] = _voltea(lado * MARCO, sube * MARCO), _voltea(lado * (1 - MARCO), sube * (1 - MARCO), ladea)
        for j, s in ((2, -1), (3, 1)):
            giros[j] = OREJA[1] * (s, 1, 1) * ore[j - 2] + np.array([-1.0, 0, 0]) * ore[j]
        giros[4:, 2] = barre
        for m, peso in ((-3, 0.6), (-2, 1.0), (-1, 1.2)):
            h = np.array(COLA[m]) - np.array(COLA[m - 1])
            giros[m] += _unit(np.cross(h, (0, 0, 1.0))) * alza * peso
        # --- eyelids
        cierra = 0.0
        if t >= parpadea:
            cierra = np.sin(np.pi * min((t - parpadea) / 0.2, 1.0)) ** 0.7 if t < parpadea + 0.2 else 0.0
            if t >= parpadea + 0.2:
                parpadea = t + rng.uniform(2.2, 5.0)
        aire = np.sin(2 * np.pi * 0.42 * t + dudas[0])
        if n >= 0:
            out.append(Postura(giros, float(aire), (float(fijo[0]), float(fijo[1])), float(cierra)))
    return out


# ------------------------------------------------------------------ to paint
@dataclass
class Trozo:
    """A piece of the animal with its own skin and coat."""
    animal: animal.Animal
    pieles: list                 # (verts, caras), metres
    abrigo: pelo.Pelaje
    amarre: Amarre               # of its locks
    formas: np.ndarray | None = None


class Vivo:
    """One animal in a video: what filmar() needs of it at each frame."""

    def __init__(self, cosa, base: Pose, semilla):
        self.cosa, self.base, self.semilla = cosa, base, semilla
        self.k = cosa.alto / animal.ANIMALES[cosa.pieza]().alto
        self.posturas = []       # one per frame
        self.trozos = []
        # The tail is its own piece: at rest it lies against the paws, and it has to leave them.
        for nombre in ("sin_cola", "cola"):
            a, pieles, (g, lo, paso) = animal.trozo(cosa.pieza, nombre)
            campo = pelo.Campo.de((g * self.k).astype(np.float32), lo * self.k, paso * self.k)
            pieles = [(v * self.k, c) for v, c in pieles]
            abrigo = pelo.pelaje(pieles, cosa.pelo, semilla=semilla, campo=campo, reglas=a.reglas(cosa.pelo, self.k))
            amarre = amarrar(a, abrigo.raiz, self.k)
            # Locks that turn together go together, so the ones that are still can be left alone.
            i = np.lexsort((abrigo.raiz[:, 2], np.round(amarre.parte @ np.arange(1, len(NOMBRES) + 1) * 3)))
            self.trozos.append(Trozo(a, pieles, abrigo.solo(i), amarre[i]))

    @property
    def mechones(self):
        return sum(len(t.abrigo.largo) for t in self.trozos)

    def igual(self, n, m):
        return self.posturas[n].igual(self.posturas[m]) and all(abs(t.formas[n] - t.formas[m]).max() < 5e-5 for t in self.trozos)

    def peinar(self, pixel, colores, tope=300_000):
        """Choose strands and paint them, once for the whole video."""
        base, marca, claro = colores
        k = self.k
        self.capas, self.suelos = [], []
        for t in self.trozos:
            p = pelo.peinar(t.abrigo, pixel * 1.25, tope, self.semilla + 1, cubre=5.0)
            p.tinte = animal.pinta(t.animal, p.raiz / k, base, marca, claro)
            self.capas.append((p, amarrar(t.animal, p.raiz, k)))
            for v, c in t.pieles:
                self.suelos.append((v, c, animal.color_piel(t.animal, v / k, animal.pinta(t.animal, v / k, base, marca, claro)), amarrar(t.animal, v, k)))
        a = self.trozos[0].animal
        self.bigotes = animal.bigotes(a, k, self.semilla, pixel)
        self.bigote = amarrar(a, self.bigotes.puntos[:, 0].astype(float), k)
        self.parpado = base * 0.42 + claro * 0.12

    def cuadro(self, n, toca=()):
        """(skins' vertices, strands, eyes, eyelids) at frame n, in the world."""
        p = self.posturas[n]
        pieles = []
        for v, _, _, am in self.suelos:
            pose = am.pose(p, self.base)
            pieles.append(pose.lleva(v))
        hebras = []
        for (peine, am), t in zip(self.capas, self.trozos):
            h = peine.hebras(t.formas[n], pose=am.pose(p, self.base), toca=toca)
            h.tinte = peine.tinte
            hebras.append(h)
        b = self.bigotes
        hebras.append(pelo.Hebras(self.bigote.pose(p, self.base).lleva(b.puntos.astype(float)).astype(np.float32), b.radio, b.tono, b.tinte))
        ojos, parpados = [], []
        mirada = _gira(_voltea(*p.ojos), np.array([1.0]))
        for s in (-1, 1):
            c = np.array(OJO["centro"]) * (s, 1, 1) * self.k
            de = np.zeros((1, len(NOMBRES)))
            de[0, :2] = 1
            pose = Amarre(c[None], de, np.zeros((1, 3)), self.k).pose(p, self.base)
            z = _unit(np.array(OJO["ve"], float) * (s, 1, 1))
            y = _unit(np.array([0, 0, 1.0]) - z[2] * z)
            ejes = np.stack([np.cross(y, z), y, z], 1)
            ojos.append(_marco(pose.giro[0] @ (ejes if mirada is None else mirada[0] @ ejes) * OJO["radio"] * self.k, pose.lleva(c[None])[0]))
            # The lid is a cap that waits above the eye, inside the head, and slides down over it.
            _, f, r, u = _ojo(s)
            a = np.radians(108) * (1 - p.cierra)
            sube = np.stack([r, u * np.cos(a) - f * np.sin(a), f * np.cos(a) + u * np.sin(a)], 1)
            parpados.append(_marco(pose.giro[0] @ sube * OJO["radio"] * 1.035 * self.k, pose.lleva(c[None])[0]))
        return pieles, hebras, ojos, parpados


def _marco(ejes, centro):
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = ejes, centro
    return m
