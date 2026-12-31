"""Un cuarto, su ventana abierta y el viento de afuera. El aire es el de ISyVG; la tela lo frena y el la empuja."""
import argparse, json, sys, time
from pathlib import Path
import numpy as np
sys.path[:0] = [str(Path(__file__).resolve().parents[3]), str(Path(__file__).resolve().parent)]
from isyvg.escenas import aire as A
from tela import Tela
from gato import cuerpo

RHO = 1.2
# metros. El muro esta en y de 0 a MURO; el cuarto en y < 0 y la calle en y > MURO
MURO, ALTO = 0.30, 2.5                          # muro de casa vieja: en el alfeizar cabe un gato
VX, VZ = (-0.5, 0.5), (0.85, 1.95)              # el hueco de la ventana
BARRA = (2.08, -0.128)                          # altura de la barra y que tan separada del muro


class Cuarto(A.Aire):
    def __init__(self, h, viento, semilla=3, hilos=4, gato=None):
        super().__init__((-1.2, -1.7, -h), (1.2, 0.9, ALTO + h), paso=h, semilla=semilla, hilos=hilos)
        x = self.lo + self.x * self.h
        X, Y, Z = x[..., 0], x[..., 1], x[..., 2]
        b = lambda d: np.clip(0.5 - d / self.h, 0, 1)
        hueco = np.maximum(np.maximum(VX[0] - X, X - VX[1]), np.maximum(VZ[0] - Z, Z - VZ[1]))      # < 0 adentro del hueco
        muro = np.maximum(np.maximum(-Y, Y - MURO), -hueco)
        self.solido = np.clip(b(muro) + b(Z) + b(ALTO - Z), 0, 1).astype(np.float32)
        if gato:                 # el viento le da la vuelta: su cuerpo con el pelo pegado
            self.solido = np.maximum(self.solido, b(gato.lejos(x.reshape(-1, 3))[0].reshape(X.shape) - 0.008)).astype(np.float32)
        self.calle = np.clip((Y - 0.55) / 0.2, 0, 1).astype(np.float32)[..., None]
        self.viento = viento
        r = np.random.default_rng(semilla)
        self.remolinos = []
        for _ in range(14):
            d = r.normal(size=3); k = d / np.linalg.norm(d) * 2 * np.pi / r.uniform(0.35, 1.6)
            a = np.cross(k, r.normal(size=3)); a *= 0.11 / np.linalg.norm(a)
            self.remolinos.append((a.astype(np.float32), (x @ k + r.uniform(0, 6.3)).astype(np.float32), k))
        # la fuerza del viento no es pareja: rachas de uno a seis segundos
        self.rachas = [(r.uniform(0.17, 1.0), r.uniform(0, 6.3), r.uniform(0, 6.3), r.uniform(0, 6.3)) for _ in range(9)]
        self.corre = 0.0

    def fuera(self, t):
        """Viento de la calle en ese instante, m/s."""
        s = lambda q: sum(np.sin(2 * np.pi * f * t + r[q]) / (1 + 2 * f) for r in self.rachas for f in (r[0],)) / 2.0
        llega = np.clip((t - 0.8) / 1.4, 0, 1); llega = llega * llega * (3 - 2 * llega)
        fuerza = self.viento * llega * max(0.12, 0.72 + 0.62 * s(1))
        return np.array([0.35 * s(2), -1.0, 0.12 * s(3)]) * fuerza

    def paso(self, dt, empuje=None):
        self._llevar(dt)
        c = self.c
        if empuje is not None:
            c[..., :3] += empuje
        U = self.fuera(self.t); n = np.linalg.norm(U)
        self.corre += n * dt
        dire = U / max(n, 1e-6)
        rem = sum(np.cos(f - self.corre * float(k @ dire))[..., None] * a for a, f, k in self.remolinos) * n
        c[..., :3] += self.calle * (U.astype(np.float32) + rem.astype(np.float32) - c[..., :3]) * min(1, dt * 12)
        c[..., 3] = 0
        self._proyecta(dt)
        for _ in range(2):
            self._choca(); self._proyecta()
        self._choca()
        self.t += dt


def reparte(aire, p, m):
    q = (p - aire.lo) / aire.h
    i = np.floor(q).astype(int); f = q - i
    i = np.clip(i, 0, np.array(aire.n) - 2)
    s = np.array([aire.n[1] * aire.n[2], aire.n[2], 1])
    out = np.zeros((int(np.prod(aire.n)), m.shape[1]))
    for c in range(8):
        o = np.array([c & 1, c >> 1 & 1, c >> 2 & 1]); w = np.where(o, f, 1 - f).prod(1); k = (i + o) @ s
        for a in range(m.shape[1]):
            out[:, a] += np.bincount(k, w * m[:, a], minlength=len(out))
    return out.reshape(*aire.n, -1).astype(np.float32)


def pliegues(x0, x1, tela, alto, s, semilla):
    """La tela fruncida en la barra: cada pliegue se lleva la tela que sobra."""
    nu = round(tela / s) + 1; nv = round(alto / s) + 1
    r = np.random.default_rng(semilla)
    n = max(3, round((x1 - x0) / 0.068))
    u = np.linspace(0, 1, 6000)
    fase = 2 * np.pi * n * (u + 0.018 * np.sin(2 * np.pi * u * 2 + r.uniform(0, 6)))
    lo, hi = 0.0, 0.12
    for _ in range(40):
        a = (lo + hi) / 2
        xs, ys = x0 + (x1 - x0) * u, a * np.sin(fase) * (0.85 + 0.15 * np.sin(2 * np.pi * u * 1.3 + 1))
        L = np.concatenate([[0], np.cumsum(np.hypot(np.diff(xs), np.diff(ys)))])
        lo, hi = (a, hi) if L[-1] < (nu - 1) * s else (lo, a)
    q = np.arange(nu) * s
    X = np.zeros((nu, nv, 3))
    X[..., 0] = np.interp(q, L, xs)[:, None]; X[..., 1] = BARRA[1] + np.interp(q, L, ys)[:, None]
    X[..., 2] = BARRA[0] - np.arange(nv) * s
    return nu, nv, X


def corre(o):
    sal = Path(o.sale); sal.mkdir(parents=True, exist_ok=True)
    mi = cuerpo() if o.gato else None
    ai = Cuarto(o.h, o.viento, hilos=o.hilos, gato=mi)
    telas = []
    for k, (a, b) in enumerate(((-0.68, -0.20), (0.20, 0.68))):
        nu, nv, X = pliegues(a, b, o.tela, o.alto, o.s, 5 + k)
        telas.append(Tela(nu, nv, o.s, X))

    toques = [0]

    def muro(p, x):
        """No entra al muro ni al piso; por el hueco si puede salir."""
        dentro = (p[:, 0] > VX[0] + 0.02) & (p[:, 0] < VX[1] - 0.02) & (p[:, 2] > VZ[0] + 0.035) & (p[:, 2] < VZ[1] - 0.02)
        toca = (p[:, 1] > -0.006) & ~dentro & (x[:, 1] < 0.03)
        p[toca, 1] = -0.006; p[toca, 0] += 0.5 * (x[toca, 0] - p[toca, 0]); p[toca, 2] += 0.3 * (x[toca, 2] - p[toca, 2])
        # el alfeizar sale 9 cm hacia el cuarto
        al = (p[:, 1] > -0.096) & (p[:, 2] < VZ[0] + 0.006) & (p[:, 2] > VZ[0] - 0.036) & (np.abs(p[:, 0]) < 0.58)
        arriba = al & (x[:, 2] > VZ[0])
        p[arriba, 2] = VZ[0] + 0.006
        p[al & ~arriba, 1] = -0.096
        p[:, 2] = np.maximum(p[:, 2], 0.004)
        if mi:                   # y no atraviesa al gato: se le recarga en el pelo
            c = np.flatnonzero((np.abs(p - mi.centro) < mi.medio + 0.03).all(1))
            if len(c):
                d, g = mi.lejos(p[c]); q = d < 0.014
                if q.any():
                    c, d, g = c[q], d[q], g[q]
                    p[c] += 0.6 * (x[c] - p[c]); d, g = mi.lejos(p[c])
                    p[c] += np.maximum(0.014 - d, 0)[:, None] * g
                    toques[0] += len(c)
    for t in telas:
        t.muro = muro
    print("aire", ai.n, "tela", telas[0].nu, telas[0].nv, flush=True)
    dt = 1 / (o.fps * o.sub)
    z = lambda t: np.zeros_like(t.x)
    for _ in range(int(o.asienta / dt)):                 # se asienta antes de que empiece el video
        for t in telas:
            t.paso(dt, -0.10 * t.v, o.n)
    for t in telas:
        t.v *= 0.2
    t0 = time.time(); dice = []
    if mi:                       # el aire alrededor del gato, para su pelo, a cada paso
        a = np.floor((mi.centro - mi.medio - 0.12 - ai.lo) / ai.h).astype(int); b = np.ceil((mi.centro + mi.medio + 0.12 - ai.lo) / ai.h).astype(int) + 1
        caja, cerca = tuple(slice(i, j) for i, j in zip(a, b)), []
    for cuadro in range(o.cuadros):
        fz = 0
        for _ in range(o.sub):
            suma = None; P = []
            for t in telas:
                N = t.normales()
                q = ((t.x - ai.lo) / ai.h).astype(np.float32)
                ua = ai._lee(ai.c.reshape(-1, 4), q)[:, :3]
                P.append((t, N, ua))
            area = reparte(ai, np.concatenate([t.x for t in telas]), np.concatenate([t.area for t in telas])[:, None])
            cubre = area[..., :1] / ai.h ** 2             # capas de tela en cada celda
            pone = []
            for t, N, ua in P:
                rel = ua - t.v
                un = (rel * N).sum(1)
                capas = ai._lee(np.repeat(cubre.reshape(-1, 1), 1, 1), ((t.x - ai.lo) / ai.h).astype(np.float32))[:, 0]
                # Lo que cruza la tela pierde presion: K v2 / 2. Implicita, para que nunca la regrese de mas.
                r = 0.5 * o.k * np.abs(un)
                acopla = dt / ai.h * np.maximum(capas, 1) + dt * RHO * t.area * t.w
                pres = RHO * r * un / (1 + r * acopla)
                f = pres[:, None] * N + 0.02 * (rel - un[:, None] * N)
                fz += np.abs(pres).mean()
                pone.append(-f * t.area[:, None] * dt / (RHO * ai.h ** 3))
                t.paso(dt, f, o.n)
            ai.paso(dt, reparte(ai, np.concatenate([t.x for t in telas]), np.concatenate(pone)))
            if mi:
                cerca.append(ai.c[caja][..., :3].astype(np.float16))
        info = dict(cuadro=cuadro, t=round(ai.t, 3), fuera=np.round(ai.fuera(ai.t), 2).tolist(), hueco=round(float(ai._lee(ai.c.reshape(-1, 4), ((np.array([[0, 0.07, 1.4]]) - ai.lo) / ai.h).astype(np.float32))[0, 1]), 2),
                    presion=round(fz / o.sub / len(telas), 2), entra=[round(float(t.x[:, 1].min()), 3) for t in telas], sale=[round(float(t.x[:, 1].max()), 3) for t in telas],
                    vmax=[round(float(np.linalg.norm(t.v, axis=1).max()), 2) for t in telas],
                    estira=[round(float(np.quantile(np.linalg.norm(np.diff(t.x.reshape(t.nu, t.nv, 3), axis=1), axis=-1) / t.s - 1, 0.99)), 4) for t in telas], toca=toques[0], s=round(time.time() - t0))
        toques[0] = 0
        dice.append(info); print(json.dumps(info), flush=True)
        np.savez(sal / f"c_{cuadro:03d}.npz", **{f"X{k}": t.x.reshape(t.nu, t.nv, 3).astype(np.float32) for k, t in enumerate(telas)})
    if mi:
        np.savez(sal / "aire.npz", c=np.stack(cerca), lo=ai.lo + a * ai.h, h=ai.h, dt=dt)
    (sal / "dice.json").write_text(json.dumps(dice))


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("sale")
    for k, v in dict(h=0.05, viento=2.2, tela=0.95, alto=1.5, s=0.014, k=30.0, asienta=3.0).items():
        a.add_argument("--" + k, type=float, default=v)
    for k, v in dict(cuadros=192, fps=24, sub=5, n=24, hilos=4, gato=1).items():
        a.add_argument("--" + k, type=int, default=v)
    corre(a.parse_args())
