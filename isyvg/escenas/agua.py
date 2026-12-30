"""Liquids that move in a video: which ones, how fine, and their surface for the picture.

How they move is worked out in motor/agua.mjs, together with the bodies: a
liquid has its weight, the pull of its surface and its thickness, and from that
come the splash, the slosh and the spill. It is solved only when something
touches the vessel or the vessel moves; a cup nobody touches stays as it is drawn.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np

from . import formas

# kg/m³, N/m (how hard the surface pulls itself together), m²/s (viscosity)
LIQUIDOS = {
    "agua": {"densidad": 998.0, "tension": 0.072, "roce": 1.0e-6},
    "cafe": {"densidad": 1000.0, "tension": 0.055, "roce": 1.2e-6},
    "te": {"densidad": 999.0, "tension": 0.062, "roce": 1.1e-6},
    "leche": {"densidad": 1030.0, "tension": 0.046, "roce": 1.9e-6},
}
# particles for all the liquid there is, by quality; and size of the cells of its surface, in cells of the solver
FINURA = {"rapida": (100_000, 0.42), "normal": (300_000, 0.36), "fina": (600_000, 0.33)}
CELDA = (0.0016, 0.006)          # m, the finest and the coarsest worth solving
CADA = 2                         # steps of the bodies in one of the liquid, at most


def pide(cosas, calidad, carpeta: Path):
    """What motor/simular.mjs needs to know. cosas: the scene; those with something in them are full."""
    llenas = [c for c in cosas if c.contenido]
    litros = sum(cabe(c) for c in llenas)
    celda = float(np.clip((litros / FINURA[calidad][0]) ** (1 / 3) * 2, *CELDA))
    return {"liquido": LIQUIDOS[llenas[0].contenido], "celda": celda, "cada": CADA, "carpeta": str(carpeta),
            "servido": [{"id": c.id, "nivel": c.alto * (formas.NIVEL[c.pieza] - 0.5)} for c in llenas]}


def cabe(c):
    """m³ of liquid in a vessel."""
    p = formas.perfil(c.pieza, c.alto)
    z = np.linspace(-c.alto / 2, c.alto * (formas.NIVEL[c.pieza] - 0.5), 200)
    a, b = p[:-1], p[1:]
    fondo = max(p[0, 1], p[-1, 1])
    total = 0.0
    for h in z[z > fondo]:
        k = (a[:, 1] > h) != (b[:, 1] > h)
        r = a[k, 0] + (h - a[k, 1]) / (b[k, 1] - a[k, 1]) * (b[k, 0] - a[k, 0])
        total += np.pi * r.min() ** 2 * (z[1] - z[0]) if len(r) else 0
    return float(total)


def superficie(pedido, cuerpos, cuadros, calidad, carpeta: Path, cuales=None, limite=600):
    """The surface of each frame, in a file of its own: from where the liquid is, without solving it again."""
    faltan = []
    for n, f in enumerate(cuadros):
        sale = carpeta / f"piel_{n:03d}.bin"
        if cuales is None or n in cuales:
            faltan.append({"particulas": str(carpeta / f"agua_{n:03d}.bin"), "sale": str(sale),
                           "cuerpos": [{"id": c["id"], "solido": c["solido"], "p": f["cosas"][c["id"]]["p"], "q": f["cosas"][c["id"]]["q"]} for c in cuerpos if c.get("solido")]})
    from . import fisica
    from .cycles import MotorError
    casa, corre = fisica._motor("node")
    guion = (fisica.AQUI if (fisica.AQUI / "piel.mjs").is_file() else casa) / "piel.mjs"
    entra = json.dumps({"celda": pedido["celda"], "paso": pedido["celda"] * FINURA[calidad][1], "cuadros": faltan})
    p = subprocess.run([corre, str(guion)], cwd=casa, input=entra.encode(), capture_output=True, timeout=limite)
    if p.returncode:
        raise MotorError("AGUA_FALLO", p.stderr.decode("utf-8", "replace")[-800:])
    return [carpeta / f"piel_{n:03d}.bin" for n in range(len(cuadros))]


def charco(agua, n):
    """Corners of what lies spilled on the table at a frame, or nothing: the picture has to hold it."""
    v = np.fromfile(Path(agua["carpeta"]) / f"agua_{n:03d}.bin", np.float32).reshape(-1, 3)
    todo, v = len(v), v[(v[:, 2] < 2 * agua["celda"]) & (np.abs(v[:, :2]) < 1).all(1)]
    if len(v) < 0.05 * todo:
        return v[:0]
    (a, b), (c, d) = np.quantile(v[:, :2], (0.03, 0.97), axis=0)
    return np.array([[x, y, 0.0] for x in (a, c) for y in (b, d)])


def leer(path: Path):
    """(points, faces, drops with their radius) of a surface."""
    raw = Path(path).read_bytes()
    n, m, k = np.frombuffer(raw, np.uint32, 3)
    v = np.frombuffer(raw, np.float32, n * 3, 12).reshape(-1, 3)
    f = np.frombuffer(raw, np.uint32, m * 4, 12 + n * 12).reshape(-1, 4)
    return v, f.astype(np.int32), np.frombuffer(raw, np.float32, k * 4, 12 + n * 12 + m * 16).reshape(-1, 4)
