"""El gato de ISyVG sentado en el alfeizar: mira lo que se mueve y el mismo aire de la cortina le mueve el pelo.

gato.py SIM: lee la tela y el aire que dejo viento.py y escribe SIM/gato.npz.
"""
import argparse, sys, time, types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np

raiz = Path(__file__).resolve().parents[3]
if "isyvg" not in sys.modules:       # solo sus animales: asi tambien corre adentro de Blender
    for n, p in (("isyvg", raiz / "isyvg"), ("isyvg.escenas", raiz / "isyvg/escenas")):
        m = types.ModuleType(n); m.__path__ = [str(p)]; sys.modules[n] = m
from isyvg.escenas import animal, animal_vivo, pelo, pelo_vivo
from isyvg.escenas.pelo_vivo import HZ, Pose

ALTO, GIRO, LUGAR = 0.36, np.radians(38), (-0.13, 0.055, 0.85)
PELO = pelo.Formato(largo=0.050)
COLORES = "#8d8a88"
SEMILLA = 20817


def base():
    c, s = np.cos(GIRO), np.sin(GIRO)
    return Pose(np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]]), np.array(LUGAR))


class cuerpo:
    """Su piel como distancia, quieto: lo que ven la tela y el viento."""
    def __init__(self):
        a, _, _, (g, lo, paso) = animal._cuerpo("gato")
        k = ALTO / a.alto
        self.campo, self.base = pelo.Campo.de((g * k).astype(np.float32), lo * k, paso * k), base()
        lado = (self.campo.n - 1) * self.campo.paso
        q = self.base.lleva(self.campo.lo + np.array([[i, j, l] for i in (0, 1) for j in (0, 1) for l in (0, 1)]) * lado)
        aire = 5.0 * k
        self.centro, self.medio = (q.min(0) + q.max(0)) / 2, np.ptp(q, axis=0) / 2 - aire * 0.8

    def lejos(self, x):
        d, g = pelo_vivo.Estorbo(self.campo, self.base)(x)
        return d, g


def vivo():
    cosa = types.SimpleNamespace(pieza="gato", alto=ALTO, pelo=PELO)
    return animal_vivo.Vivo(cosa, base(), SEMILLA)


def ve(sim, cuadros, fps=24):
    """Lo que hay para mirar: la orilla de cada cortina que da a la ventana, en cada paso."""
    X = [np.load(sim / f"c_{n:03d}.npz") for n in range(cuadros)]
    t = np.arange((cuadros - 1) * HZ // fps + 1) / HZ
    pistas = {}
    for q, i in (("X0", -1), ("X1", 0)):
        p = np.stack([z[q][i, -30:].mean(0) for z in X]).astype(float)
        p = np.stack([np.interp(t, np.arange(cuadros) / fps, p[:, a]) for a in range(3)], 1)
        n = 41; w = np.hanning(n); w /= w.sum()
        p = np.stack([np.convolve(np.pad(p[:, a], n // 2, "edge"), w, "valid") for a in range(3)], 1)
        pistas[q] = (p, np.gradient(p, 1 / HZ, axis=0))
    return [{q: (p[k], v[k]) for q, (p, v) in pistas.items()} for k in range(len(t))]


def mueve(args):
    """Un punado de mechones por todo el video, con el aire que les toca."""
    abrigo, amarre, posturas, asienta, sim, cada = args
    A = np.load(Path(sim) / "aire.npz"); c, lo, h, da = A["c"].astype(np.float32), A["lo"], float(A["h"]), float(A["dt"])
    N = np.array(c.shape[1:4]); salto = np.array([N[1] * N[2], N[2], 1]); c = c.reshape(len(c), -1, 3)
    b = base()

    def lee(x, t):
        q = ((x - lo) / h).clip(0, N - 1.001); i = q.astype(int); f = q - i; k = i @ salto
        s = min(max(t / da - 1, 0), len(c) - 1.001); j = int(s); s -= j
        out = 0.0
        for e in range(8):
            o = np.array([e & 1, e >> 1 & 1, e >> 2 & 1]); w = np.where(o, f, 1 - f).prod(-1)[..., None]; a = k + o @ salto
            out = out + w * (c[j][a] * (1 - s) + c[j + 1][a] * s)
        return out
    # Remolinos de 4 a 14 cm: la malla no los alcanza a ver. Un quinto del viento local, y viajan con el (estimado).
    r = np.random.default_rng(SEMILLA); olas = []
    for lam in np.geomspace(0.04, 0.14, 9):
        d = r.normal(size=3); k = d / np.linalg.norm(d) * 2 * np.pi / lam; e = np.cross(k, r.normal(size=3)); olas.append((k, e / np.linalg.norm(e), r.uniform(0, 6.3)))
    lleva = np.concatenate([[np.zeros(3)], np.cumsum(c.mean(1), 0) * 0.6 * da])      # cuanto ha corrido el aire

    def remolino(x, t, v):
        s = lleva[min(int(t / da), len(lleva) - 1)] + 0.6 * (t % da) * v.mean((0, 1))
        return 0.2 * np.linalg.norm(v, axis=-1, keepdims=True) * sum(np.sin((x - s) @ k + f)[..., None] * e for k, e, f in olas) * (2 / len(olas)) ** 0.5
    pose = lambda n: amarre.pose(posturas[max(n, 0)], b)
    v, out, rap = pelo_vivo.Vivo(abrigo, pose(0)), [], []
    mesa = pelo_vivo.mesa(LUGAR[2])
    for n in range(-asienta, len(posturas)):
        P = pose(n)
        x = P.lleva(abrigo.raiz)[:, None] + v.q * v.L
        # La malla del aire es mas gruesa que el pelo: el viento que le toca es el que pasa rozando el cuerpo.
        aire = lee(x + P.gira(abrigo.normal)[:, None] * h, n / HZ) if n >= 0 else 0.0
        if n >= 0: aire = aire + remolino(x, n / HZ, aire)
        v.paso(P, [mesa], aire)
        if n >= 0 and n % cada == 0:
            out.append(v.forma().astype(np.float32)); rap.append(np.linalg.norm(v.v[:, -1], axis=-1).mean())
    return np.stack(out), np.array(rap)


def corre(o):
    sim = Path(o.sim); cuadros = len(list(sim.glob("c_*.npz"))); t0 = time.time()
    pasos = ve(sim, cuadros); cada = HZ // 24
    posturas = animal_vivo.vivir(ALTO, base(), pasos, (), SEMILLA)
    V = vivo(); print("mechones", V.mechones, "cuadros", cuadros, round(time.time() - t0), "s", flush=True)
    pide, de = [], []
    for k, t in enumerate(V.trozos):
        for i, a in t.abrigo.trozos(o.monton):
            pide.append((a, t.amarre[i], posturas, HZ, str(sim), cada)); de.append(k)
    if o.prueba: pide, de = pide[:: o.prueba], de[:: o.prueba]
    with ProcessPoolExecutor(o.hilos) as ex:
        hechas = []
        for r in ex.map(mueve, pide):
            hechas.append(r); print("MONTON", len(hechas), "de", len(pide), round(time.time() - t0), "s", flush=True)
    formas = {f"f{k}": np.concatenate([m for q, (m, _) in zip(de, hechas) if q == k], 1).astype(np.float32) for k in range(len(V.trozos)) if k in de}
    rap = np.mean([r for _, r in hechas], 0); print("puntas m/s por cuadro", np.round(rap[::12], 3).tolist())
    p = posturas[::cada]
    np.savez(sim / "gato.npz", **formas, giros=np.stack([q.giros for q in p]), aire=[q.aire for q in p], ojos=[q.ojos for q in p], cierra=[q.cierra for q in p])
    print("LISTO", round(time.time() - t0), "s")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("sim"); a.add_argument("--hilos", type=int, default=4); a.add_argument("--monton", type=int, default=600); a.add_argument("--prueba", type=int, default=0)
    corre(a.parse_args())
