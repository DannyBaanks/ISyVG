"""Tela: casi no se estira, se deforma facil en diagonal y se dobla con nada. XPBD con pasos muy chicos.

Trae dobladillo pesado, un tope de estiron y no se atraviesa a si misma.
"""
import numpy as np

G = 9.81


class Tela:
    def __init__(self, nu, nv, s, X, gramos=0.075, estira=900.0, sesga=25.0, dobla=6e-6, dobladillo=3.0, grueso=None):
        """X: (nu, nv, 3) de arriba (j = 0) hacia abajo. gramos kg/m2, estira y sesga N/m, dobla N m."""
        self.nu, self.nv, self.s = nu, nv, s
        self.x = X.reshape(-1, 3).astype(float); self.v = np.zeros_like(self.x)
        i, j = np.meshgrid(np.arange(nu), np.arange(nv), indexing="ij")
        self.id = ident = i * nv + j
        area = np.zeros((nu, nv))
        for a in (0, 1):
            for b in (0, 1):
                area[a:nu - 1 + a, b:nv - 1 + b] += s * s / 4
        self.area = area.ravel()
        m = area * gramos
        m[:, -3:] *= dobladillo
        m[0] *= 1.6; m[-1] *= 1.6                     # orillas cosidas
        self.m = m.ravel()
        self.w = 1 / self.m
        self.fijo = (j == 0).ravel()
        self.w[self.fijo] = 0
        self.grueso = grueso or 0.9 * s             # menor que el tejido y los nudos se cuelan entre nudos
        E = []

        def tramo(a, b, l, par, k):
            for p in (0, 1):
                q = (par.ravel() % 2) == p
                E.append((a.ravel()[q], b.ravel()[q], l, 1 / k))
        tramo(ident[:-1], ident[1:], s, i[:-1], estira)
        tramo(ident[:, :-1], ident[:, 1:], s, j[:, :-1], estira)
        d = s * 2 ** 0.5
        tramo(ident[:-1, :-1], ident[1:, 1:], d, i[:-1, :-1], sesga)
        tramo(ident[1:, :-1], ident[:-1, 1:], d, i[:-1, :-1], sesga)
        self.E = [(a, b, l, c, self.w[a] + self.w[b]) for a, b, l, c in E]
        hilos = [(a, b, l, 0, self.w[a][:, None], self.w[b][:, None]) for a, b, l, c in E[:4]]
        self.hilos, self.tope = hilos + hilos[::-1], 1.03
        F = []
        for p in range(3):
            q = (i[1:-1] % 3 == p); F.append((ident[:-2][q], ident[1:-1][q], ident[2:][q]))
        for p in range(3):
            q = (j[:, 1:-1] % 3 == p); F.append((ident[:, :-2][q], ident[:, 1:-1][q], ident[:, 2:][q]))
        self.F = [(a, c, b, s * s / dobla, self.w[a] + 4 * self.w[c] + self.w[b]) for a, c, b in F]
        self.ij = np.stack([i.ravel(), j.ravel()], 1)
        self.muro = lambda p, x: None

    def normales(self):
        X = self.x.reshape(self.nu, self.nv, 3)
        n = np.cross(np.gradient(X, axis=0), np.gradient(X, axis=1))
        return (n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)).reshape(-1, 3)

    def cerca(self):
        """Pares de nudos que estan pegados en el aire pero lejos en la tela."""
        g = self.grueso * 1.6
        c = np.floor(self.x / g).astype(np.int64); c -= c.min(0) - 1
        n = c.max(0) + 2
        k = (c[:, 0] * n[1] + c[:, 1]) * n[2] + c[:, 2]
        o = np.argsort(k, kind="stable"); ks = k[o]
        A, B = [], []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    q = k + (dx * n[1] + dy) * n[2] + dz
                    lo = np.searchsorted(ks, q, "left"); hi = np.searchsorted(ks, q, "right")
                    cu = hi - lo
                    if not cu.any():
                        continue
                    a = np.repeat(np.arange(len(k)), cu)
                    b = o[np.repeat(lo, cu) + np.arange(cu.sum()) - np.repeat(np.cumsum(cu) - cu, cu)]
                    z = a < b
                    A.append(a[z]); B.append(b[z])
        a, b = np.concatenate(A), np.concatenate(B)
        lejos = np.abs(self.ij[a] - self.ij[b]).max(1) > 2
        return a[lejos], b[lejos]

    def paso(self, dt, empuje, n=12):
        """empuje: N/m2 por nudo (N, 3)."""
        h = dt / n
        w, x, v = self.w, self.x, self.v
        ac = empuje * (self.area * w)[:, None]
        ac[:, 2] -= G * (w > 0)
        T = [(a, b, l, c / h ** 2 + ww, w[a][:, None], w[b][:, None]) for a, b, l, c, ww in self.E]
        F = [(a, c, b, 1 / (ww + suave / h ** 2)[:, None], w[a][:, None], w[b][:, None], 2 * w[c][:, None]) for a, c, b, suave, ww in self.F]
        pa, pb = self.cerca()
        for _ in range(n):
            v += h * ac
            p = x + h * v
            for a, c, b, k, wa, wb, wc in F:
                g = (p[a] + p[b] - 2 * p[c]) * k
                p[a] -= wa * g; p[b] -= wb * g; p[c] += wc * g
            for a, b, L, k, wa, wb in T:
                d = p[b] - p[a]
                l = np.sqrt((d * d).sum(1))
                g = ((l - L) / k / np.maximum(l, 1e-9))[:, None] * d
                p[a] += wa * g; p[b] -= wb * g
            # Un hilo tejido da un poco y ya: lo que pasa de ahi se le pasa al vecino, de arriba abajo y de vuelta.
            for a, b, L, k, wa, wb in self.hilos:
                d = p[b] - p[a]
                l2 = (d * d).sum(1); q = l2 > (L * self.tope) ** 2
                if q.any():
                    a, b, d, l, wa, wb = a[q], b[q], d[q], np.sqrt(l2[q]), wa[q], wb[q]
                    g = ((1 - L * self.tope / l) / (wa + wb + 1e-12)[:, 0])[:, None] * d
                    p[a] += wa * g; p[b] -= wb * g
            if len(pa):
                d = p[pb] - p[pa]; l = np.sqrt((d * d).sum(1)); q = l < self.grueso
                if q.any():
                    a, b, d, l = pa[q], pb[q], d[q], l[q]
                    g = (0.4 * (self.grueso - l) / np.maximum(l, 1e-9) / (w[a] + w[b] + 1e-9))[:, None] * d
                    np.add.at(p, a, -w[a][:, None] * g); np.add.at(p, b, w[b][:, None] * g)
            self.muro(p, x)
            v[:] = (p - x) / h
            x[:] = p
        # la tela gasta algo de movimiento al doblarse: solo el que cambia de un nudo al siguiente
        V = v.reshape(self.nu, self.nv, 3); P = np.pad(V, ((1, 1), (1, 1), (0, 0)), mode="edge")
        lap = P[2:, 1:-1] + P[:-2, 1:-1] + P[1:-1, 2:] + P[1:-1, :-2] - 4 * V
        V += min(0.2, 6 * dt) * lap
        v[self.fijo] = 0
