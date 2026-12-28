"""A coat that moves: the rods of pelo.py, in time.

Same bending, same weight, same contacts. A moving coat only adds what a still
one has no use for:

  inertia   a lock goes on where it was going until its own stiffness says no
  air       it brakes what sticks out, much less what is deep in the coat
  rubbing   hair against hair: what makes it calm down instead of ringing

Nothing here knows what the body is or why it moves. It gets a pose at each
step and gives back where the locks are.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .pelo import FIBRAS, G, NODOS, Campo, Pelaje, _firmeza, _varilla, estorbos

HZ = 240            # fixed step; every fps of a video divides it
AIRE = 1.2          # kg/m³
ARRASTRE = 1.2      # drag coefficient of a cylinder, which is what a lock looks like to the air
ROCE = 9.0          # 1/s, how fast hair rubbing on hair eats what moves against the body. Estimated
SECO = 1.5          # m/s², the part of the rubbing that does not fade as it slows down, so hair comes to a stop. Estimated
MECE = 14           # solver rounds per step: it starts from the last one, so few are enough


@dataclass
class Pose:
    """Where a rigid thing is: x -> giro @ x + va."""
    giro: np.ndarray = field(default_factory=lambda: np.eye(3))
    va: np.ndarray = field(default_factory=lambda: np.zeros(3))

    def gira(self, x):
        return x @ self.giro.T

    def desgira(self, x):
        return x @ self.giro

    def lleva(self, x):
        return self.gira(x) + self.va

    def trae(self, x):
        return self.desgira(x - self.va)

    def cuerpo(self):
        """The pose of the whole thing."""
        return self


@dataclass
class Estorbo:
    """Another thing in the way, as distance to its skin wherever it is now."""
    campo: Campo
    pose: Pose

    def __call__(self, x):
        y = self.pose.trae(x)
        c = self.campo
        hi = c.lo + (c.n - 1) * c.paso
        d, g = c.mira(y)
        # Off its grid, how far off counts too.
        return d + np.linalg.norm(np.maximum(np.maximum(c.lo - y, y - hi), 0), axis=-1), g @ self.pose.giro.T

    def cerca(self, pose, radio):
        """Could it touch a coat that reaches `radio` around the middle of its body?"""
        c, lado = self.campo, (self.campo.n - 1) * self.campo.paso / 2
        return np.linalg.norm(self.pose.lleva(c.lo + lado) - pose.va) < radio + np.linalg.norm(lado)


def mesa(suelo):
    return lambda x: (x[..., 2] - suelo, np.array([0.0, 0.0, 1.0]))


def soplo(f):
    """What air does to a lock of this hair: drag over mass, 1/m. Wide light locks fly, damp ones do not."""
    ancho = 0.6 * f.ancho()
    masa = f.por_cm2 * 1e4 * f.ancho() ** 2 * FIBRAS[f.fibra]["densidad"] * np.pi * f.grosor ** 2 / 4 * f.peso
    return 0.5 * AIRE * ARRASTRE * ancho / masa


class Vivo:
    """The state of one coat between steps. World axes, measured from each root."""

    def __init__(self, abrigo: Pelaje, pose: Pose | None = None, suelo=None, roce=(ROCE, SECO), aire=True):
        self.p, self.pose, self.roce = abrigo, pose or Pose(), roce
        self.dt = 1 / HZ
        self.k = soplo(abrigo.formato) if aire else 0.0
        self.suelo = [] if suelo is None else [mesa(suelo)]
        L, h, N = abrigo.largo, 1 / NODOS, NODOS
        self.L = L[:, None, None]
        gamma = abrigo.formato.caida(L)
        K, D, load = _varilla()
        self.mu, self.nu = _firmeza(gamma, True)
        # Mass against stiffness for this step. What moves fast is held to its length harder.
        self.masa = (gamma * L / (G * self.dt ** 2))[:, None, None] * load[None, :, None]
        self.mu = self.mu + self.masa.max(1, keepdims=True)
        self.inv = np.linalg.inv(K + self.mu / h * (D.T @ D) + self.nu * np.eye(N) + self.masa * np.eye(N))
        self.peso = np.zeros((len(L), N, 3))
        self.peso[..., 2] = -gamma[:, None] * load
        self.q = self.pose.gira(abrigo.forma[:, 1:] / self.L)
        self.z = self._tramos(self.q)
        self.u = np.zeros_like(self.q)
        self.v = np.zeros_like(self.q)      # m/s
        self.d = abrigo.campo.mira(abrigo.raiz[:, None] + abrigo.forma[:, 1:])[0]    # how far from the skin

    @staticmethod
    def _tramos(q):
        e = q.copy()
        e[:, 1:] -= q[:, :-1]
        return e

    def forma(self):
        """The locks as pelo.Pelaje.forma has them: in the body's own axes, metres from the root."""
        q = np.concatenate([np.zeros((len(self.q), 1, 3)), self.q], 1)
        return self.pose.desgira(q * self.L)

    def lleva_a(self, pose: Pose):
        """The body went there so gently that the hair only went along."""
        lleva = lambda x: pose.gira(self.pose.desgira(x))
        self.q, self.z, self.u, self.v, self.pose = lleva(self.q), lleva(self.z), lleva(self.u), 0 * self.v, pose

    def paso(self, pose: Pose, otros=(), viento=(0.0, 0.0, 0.0)):
        """One step of HZ: the body goes to `pose` and the hair follows as it can."""
        p, h, dt, L = self.p, 1 / NODOS, self.dt, self.L
        raiz = self.pose.lleva(p.raiz)[:, None]
        x = raiz + self.q * L
        arrastra = (pose.lleva(self.pose.trae(x)) - x) / dt     # what the body itself does there
        fuera = (self.d / max(p.hondo, 0.2 * p.formato.largo)).clip(0, 1)[..., None]
        aire = arrastra + fuera * (np.asarray(viento) - arrastra)     # the coat carries its own air along
        ka = self.k * np.linalg.norm(aire - self.v, axis=-1, keepdims=True)
        kr = self.roce[0] + self.roce[1] / (np.linalg.norm(self.v - arrastra, axis=-1, keepdims=True) + 1e-3)
        v = (self.v + dt * (ka * aire + kr * arrastra)) / (1 + dt * (ka + kr))
        otros = [*self.suelo, *otros]
        self.pose, nueva = pose, pose.lleva(p.raiz)[:, None]
        libre = (x + dt * v - nueva) / L
        sale = pose.gira(p.sale)

        y = nueva + libre * L
        self.d, g = p.campo.mira(pose.trae(y))
        plano, alto = estorbos(y, libre, p.largo, p.pila, self.d, pose.gira(g), otros)
        f = self.peso + self.masa * libre
        f[:, 0] += 2 / h ** 2 * sale
        q, z, u = libre, self.z, self.u
        for _ in range(MECE):
            falta = alto - np.einsum("nij,nij->ni", q, plano)
            w = q + np.maximum(falta, 0)[..., None] * plano
            tira = z - u
            tira[:, :-1] -= tira[:, 1:]       # what pulls on each node: its segment less the next one
            q = self.inv @ (f + self.mu / h * tira + self.nu * w)
            e = self._tramos(q) + u
            z = e * (h / np.sqrt(np.einsum("nij,nij->ni", e, e)))[..., None]
            u = e - z
        # Every segment exactly its length.
        e = self._tramos(q)
        q = np.cumsum(e * (h / np.sqrt(np.einsum("nij,nij->ni", e, e)))[..., None], 1)
        self.v = (nueva + q * L - x) / dt
        self.q, self.z, self.u = q, z, u
        return self

    @property
    def quieto(self):
        """Still to the eye. A lock caught between two things may go on trembling a hair's breadth."""
        v = np.linalg.norm(self.v, axis=-1).max(1)
        return bool(v.max() < 2e-2 and np.quantile(v, 0.995) < 2e-3)

    def rapidez(self):
        """The fastest any lock moves, m/s."""
        return float(np.linalg.norm(self.v, axis=-1).max())


def mover(abrigo: Pelaje, camino, otros, cada, cuadros, amarre=None):
    """A coat along a path: (cuadros, n, NODOS + 1, 3), its locks at every `cada` steps.

    camino: a pose per step and if the body sleeps. otros: (Campo, camino) of
    everything else. What comes before the last `cuadros` frames is there for
    the hair to settle and is not kept. amarre: for a body that bends, what
    turns its posture into a pose for each lock; then camino has (base, posture).
    """
    en = (lambda x: x) if amarre is None else (lambda x: amarre.pose(x[1], x[0]))
    if amarre is not None:
        camino = [(x, suave) for (x, _), suave in zip(camino, _suave(amarre[::40], [x for x, _ in camino]))]
    v, out, atras = Vivo(abrigo, en(camino[0][0])), [], None
    desde = len(camino) - 1 - (cuadros - 1) * cada
    for n, (pose, dormida) in enumerate(camino):
        if n < desde or not (dormida and v.quieto and all(c[n][1] for _, c in otros)):
            if atras is not None:
                v.lleva_a(en(atras))
            pose, atras = en(pose), None
            toca = [e for campo, c in otros if (e := Estorbo(campo, c[n][0])).cerca(pose.cuerpo(), abrigo.radio)]
            v.paso(pose, toca + [mesa(0.0)] * bool(pose.cuerpo().va[2] > -1e-3))     # off the table there is no table
        elif amarre is not None:
            atras = pose
        if n >= desde and (n - desde) % cada == 0:
            out.append(v.forma().astype(np.float32))
    return np.stack(out)


def _suave(amarre, camino):
    """At which steps a part of a body moves so gently that its hair does not notice: a breath, a leg that stands.

    Under a twentieth of its weight in acceleration, slower than a breeze, and
    not tilted more than a degree since it was last left alone.
    """
    poses = [amarre.pose(postura, base) for base, postura in camino]
    x, R = np.stack([p.lleva(amarre.x) for p in poses]), np.stack([p.giro for p in poses])
    v = np.diff(x, axis=0, prepend=x[:1]) * HZ
    a = np.diff(v, axis=0, prepend=v[:1]) * HZ
    calma = (np.linalg.norm(a, axis=-1).max(1) < 0.5) & (np.linalg.norm(v, axis=-1).max(1) < 0.12)
    out, desde = [], 0
    for n, c in enumerate(calma):
        if not c or np.einsum("nij,nij->n", R[desde], R[n]).min() < 1 + 2 * np.cos(np.radians(1.0)):
            c, desde = False, n
        out.append(bool(c))
    return out
