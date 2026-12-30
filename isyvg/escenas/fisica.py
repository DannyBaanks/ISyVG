"""What things are made of when they fall: shapes, matter and the way to Rapier.

The picture asks where things are; a video also asks how heavy, how rough and
how bouncy. Everything free on the table is a rigid body, also what nobody
pushes: if the book stays still it is because the physics keeps it still.

Rapier runs outside, in `motor/simular.mjs`, with Bun or Node. It is not
shipped: `cd isyvg/escenas/motor && bun install`. ISYVG_RAPIER points to
another folder that has it installed.

Every number in MATERIA is an estimate from common tables, not a measurement.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from math import cos, sin
from pathlib import Path

import numpy as np

from . import agua, animal, formas, pelo
from .cycles import MotorError

AQUI = Path(__file__).with_name("motor")
G = 9.81
HZ = 480                   # fixed step; each frame takes a whole number of them
FINO = 8                   # steps inside each, when there is hair: at 2 m/s a coat is crossed in one of the big ones
FPS = (12, 24, 30)
EMPUJES = {"nada": 0.0, "suave": 0.15, "medio": 0.45, "fuerte": 0.90}   # m/s when let go

# kg/m3, friction, bounce (restitution)
MATERIA = {
    "ceramica": (2100, 0.50, 0.15), "barro": (1800, 0.60, 0.10), "vidrio": (2500, 0.40, 0.20),
    "acero": (7850, 0.40, 0.30), "cobre": (8900, 0.40, 0.20), "oro": (19300, 0.40, 0.10),
    "madera": (700, 0.50, 0.30), "marmol": (2700, 0.45, 0.25), "plastico": (950, 0.35, 0.45),
    "goma": (1100, 0.90, 0.75), "tela": (480, 0.60, 0.10), "cera": (900, 0.50, 0.10),
    "pelaje": (90, 0.60, 0.10),   # something stuffed, with its coat on
    None: (620, 0.70, 0.55),   # the orange, which has no material: it floats, so it is lighter than water
}
RUEDA = {"naranja": 0.006, "esfera": 0.003}      # rolling resistance, where it rolls by nature
RUEDA_OTRA = 0.01
FIBRAS_K = 0.01   # van Wyk's constant for a mass of fibres, for how hard pressed hair pushes back. Wool, about
ASIENTA = 0.6     # s, for what already lies on its coat to sink into it before the video starts
LLENO = {"taza": 0.35, "vaso": 0.30, "botella": 0.35}   # how much of the solid shape is wall
HUECAS = tuple(LLENO)

# What stands on nothing analytic yet. A solid shape in its place would lie:
# an orange would rest on an invisible lid instead of going in.
SIN_FISICA = {"plato": "es hondo", "cuadro": "se sostiene recargado"}


def _forma(cosa):
    """The same thing the picture draws, as a shape the physics can hold."""
    h = cosa.alto
    if cosa.pieza in animal.ANIMALES:      # it stays where it sits: things bump into it, it is not pushed
        body = formas.hacer(cosa.pieza, h)[0]
        caras = np.concatenate([body.caras[:, [0, 1, 2]], body.caras[:, [0, 2, 3]]])
        return {"tipo": "malla", "puntos": (body.verts - np.array([0, 0, h / 2])).round(5).tolist(), "caras": caras.tolist()}, h / 2
    if cosa.pieza in ("naranja", "esfera"):
        return {"tipo": "esfera", "r": h / 2}, h / 2
    if cosa.pieza == "libro":
        return {"tipo": "caja", "medio": [0.074, 0.106, h / 2]}, h / 2
    if cosa.pieza == "caja":
        return {"tipo": "caja", "medio": [h / 2] * 3}, h / 2
    body = formas.hacer(cosa.pieza, h)[0].verts - np.array([0, 0, h / 2])
    r = float(np.hypot(body[:, 0], body[:, 1]).max())
    if cosa.pieza in ("taza", "cilindro", "vela"):   # the handle hits nothing
        return {"tipo": "cilindro", "medio_alto": h / 2, "r": r}, r
    # Round and flat at once: a cylinder for a foot, so that it stands still, and its outline from a hair above.
    puntos = formas.envolvente(formas.perfil(cosa.pieza, h))
    pie = float(np.hypot(*puntos[puntos[:, 2] < puntos[:, 2].min() + 1e-6, :2].T).max())
    puntos[:, 2] = np.maximum(puntos[:, 2], 0.0005 - h / 2)
    return {"tipo": "envolvente", "puntos": puntos.round(6).tolist(), "pie": {"tipo": "cilindro", "medio_alto": 0.002, "r": round(pie, 6), "z": 0.002 - h / 2}}, r


def _blando(cosa, forma):
    """What the coat leaves hard, and how the hair over it gives. None without hair."""
    if not cosa.pelo or cosa.pieza in animal.ANIMALES:
        return None
    f, body = cosa.pelo, formas.hacer(cosa.pieza, cosa.alto, True)[0]
    verts = body.verts - np.array([0, 0, cosa.alto / 2])
    hondo = pelo.hondura([(verts, body.caras)], f)
    dentro = {k: [x - hondo for x in v] if isinstance(v, list) else v - hondo for k, v in forma.items() if k != "tipo"} | {"tipo": forma["tipo"]}
    # Every shape that takes hair keeps its form when it shrinks by the depth of the coat.
    medio = np.abs(verts).max(0)
    piel = verts * (medio - hondo) / medio
    a = pelo.area(piel, body.caras)
    n = int(np.clip(a / 0.25e-4, 200, 1500))
    x, normal = pelo.sembrar(piel, body.caras, n, np.random.default_rng(3))
    return {"forma": dentro, "alto": hondo, "solido": float(f.por_cm2 * 1e4 * np.pi * f.grosor ** 2 / 4 * f.largo),
            "dureza": FIBRAS_K * pelo.FIBRAS[f.fibra]["joven"],
            "puntos": np.column_stack([x, normal, np.full(n, a / n)]).round(7).tolist()}


def solido(cosa):
    """The thing as a liquid meets it: a ball, a box or something turned, with its hollow."""
    if cosa.pieza in animal.ANIMALES:
        return None
    forma = _forma(cosa)[0]
    if forma["tipo"] in ("esfera", "caja"):
        return forma
    return {"tipo": "torno", "perfil": formas.perfil(cosa.pieza, cosa.alto).round(6).tolist()}


def _lleno(cosa):
    """What a bowl holds, in times its own weight."""
    p = formas.perfil(cosa.pieza, cosa.alto)
    pared = abs(np.pi * np.sum((p[1:, 1] - p[:-1, 1]) * (p[1:, 0] ** 2 + p[1:, 0] * p[:-1, 0] + p[:-1, 0] ** 2) / 3))
    return 1000 * agua.cabe(cosa) / (MATERIA[cosa.material][0] * pared)


def cuerpo(cosa, sube=0.0, v=(0.0, 0.0, 0.0), moja=False):
    """A thing of the scene as a rigid body, `sube` metres above its place. moja: there is a liquid that moves."""
    densidad, roza, rebota = MATERIA[cosa.material]
    if cosa.pieza == "cuenco" and not moja:      # always hollow; what is in it, if it stays still, only weighs
        c = cuerpo(cosa, sube, v, moja=True)
        return c | {"densidad": densidad * (1 + (_lleno(cosa) if cosa.contenido else 0))}
    lleno = LLENO.get(cosa.pieza, 1.0)
    densidad *= lleno
    if cosa.contenido and not moja:
        densidad += 1000 * (1 - lleno) * 0.8
    forma, r = _forma(cosa)
    x, y, z = cosa.at
    blando = _blando(cosa, forma)
    # malla() turns by +giro with row vectors, which is a turn of +giro around z.
    c = {"id": cosa.id, "forma": forma, "fijo": cosa.pieza in animal.ANIMALES, "radio": r, "densidad": densidad, "rozamiento": roza, "restitucion": rebota,
            "blando": blando,
            "rodar": 0 if blando or cosa.pieza in ("libro", "caja") else RUEDA.get(cosa.pieza, RUEDA_OTRA),
            "p": [x, y, z + cosa.alto / 2 + sube], "q": [0.0, 0.0, sin(cosa.giro / 2), cos(cosa.giro / 2)], "v": list(v), "suelta": sube > 0 or any(v)}
    if moja:
        c["solido"] = solido(cosa)
        if c["solido"] and c["solido"]["tipo"] == "torno":      # its true wall, and what it holds weighs by itself
            c |= {"densidad": MATERIA[cosa.material][0], "gajos": [q.round(6).tolist() for q in formas.gajos(formas.perfil(cosa.pieza, cosa.alto))]}
    return c


def suelo(lugar):
    """The table and the wall Bob draws (bob._set), so nothing crosses them."""
    fijo = {"fijo": True, "q": [0.0, 0.0, 0.0, 1.0], "rozamiento": 0.55, "restitucion": 0.25}
    if lugar.startswith("mesa"):
        return [fijo | {"id": "mesa", "forma": {"tipo": "caja", "medio": [1.5, 0.925, 0.025]}, "p": [0.0, -0.175, -0.025]},
                fijo | {"id": "pared", "forma": {"tipo": "caja", "medio": [6.0, 0.025, 3.0]}, "p": [0.0, 1.525, 1.0]}]
    # The studio's floor curves up at the back; here it ends in a wall where the curve starts.
    return [fijo | {"id": "suelo", "forma": {"tipo": "caja", "medio": [5.0, 2.25, 0.025]}, "p": [0.0, -1.25, -0.025]},
            fijo | {"id": "fondo", "forma": {"tipo": "caja", "medio": [5.0, 0.025, 2.0]}, "p": [0.0, 1.025, 2.0]}]


def matriz(q):
    """Rapier's quaternion, (x, y, z, w) in that order, as a rotation matrix."""
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def _motor(mejor="bun"):
    """The folder with Rapier installed and what runs it. Same numbers with either; for liquids Node is twice as fast."""
    env = os.environ.get("ISYVG_RAPIER")
    casa = Path(env).expanduser() if env else AQUI
    corre = shutil.which(mejor) or shutil.which("bun") or shutil.which("node")
    if not corre or not (casa / "node_modules/@dimforge/rapier3d-deterministic-compat").is_dir():
        raise MotorError("SIN_RAPIER", f"Para simular hacen falta Bun o Node y Rapier. Instálalo con: cd {AQUI} && bun install")
    return casa, corre


def simular(cuerpos, lugar, cuadros, fps, limite=120, agua=None):
    """Poses `fps` times a second, touches, masses and energy, as the engine reports them.

    agua: what agua.pide() says of a liquid that moves; it leaves its frames in a folder.
    """
    casa, corre = _motor("node" if agua else "bun")
    guion = AQUI / "simular.mjs"
    if casa != AQUI:   # modules resolve from where the script is
        guion = casa / "simular.mjs"
        if falta := [p.name for p in sorted(AQUI.glob("*.mjs")) if not (casa / p.name).is_file()]:
            raise MotorError("SIN_RAPIER", f"Falta {' y '.join(falta)} en {casa}: copia ahí los .mjs de {AQUI}")
    blandos = any(c["blando"] for c in cuerpos)
    hz = HZ * (FINO if blandos else 1)
    pide = {"dt": 1 / hz, "pasos_por_cuadro": hz // fps, "cuadros": cuadros, "gravedad": G,
            "asienta": ASIENTA if blandos else 0, "cuerpos": [*suelo(lugar), *cuerpos], "agua": agua}
    try:
        p = subprocess.run([corre, str(guion)], cwd=casa, input=json.dumps(pide).encode(), capture_output=True, timeout=limite)
    except subprocess.TimeoutExpired:
        raise MotorError("TARDO_DEMASIADO", f"La física pasó de {limite} s. Usa menos cosas o menos segundos") from None
    try:
        sale = json.loads(p.stdout)
    except ValueError:
        tail = " | ".join(x for x in p.stderr.decode("utf-8", "replace").splitlines() if x.strip())[-800:]
        raise MotorError("RAPIER_FALLO", f"salida {p.returncode}: {tail}") from None
    # What sits there on its own has a place in every frame as well.
    quietos = {c["id"]: {"p": c["p"], "q": c["q"], "v": [0.0] * 3, "w": [0.0] * 3, "dormida": True} for c in cuerpos if c["fijo"]}
    for f in sale["cuadros"]:
        f["cosas"] |= quietos
    return sale | {"pasos_por_segundo": hz}
