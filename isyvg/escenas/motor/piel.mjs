// The surface of a liquid from its particles, for the picture. Reads JSON on
// stdin: {celda, paso, cuadros: [{particulas, sale, cuerpos: [{id, solido, p, q}]}]}.
// For each frame it writes `sale`: how many points, faces and drops (3 uint32),
// the points (float32 x 3), the faces (uint32 x 4) and the drops (float32 x 4,
// with their radius): the ones that fly on their own, too small for a surface.

import { readFileSync, writeFileSync } from "node:fs";
import { Agua, Cuerpo } from "./agua.mjs";
import { Charco, HONDO, BAJO } from "./charco.mjs";

const { min, max, floor, ceil, sqrt } = Math;
const e = JSON.parse(readFileSync(0, "utf8"));
const v3 = ([x, y, z]) => ({ x, y, z }), cero = v3([0, 0, 0]);

function piel({ particulas, sale, cuerpos }) {
  const raw = readFileSync(particulas), x = new Float32Array(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.length)), np = x.length / 3;
  const h = e.celda, m = e.paso, R = 1.3 * h, m1 = 1 / m, dx = h / 2;
  const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
  // Alone or in company: how many share its cell and the ones around.
  const caja = new Map(), llave = (p) => (floor(x[p * 3] / h) + 4096) * 67108864 + (floor(x[p * 3 + 1] / h) + 4096) * 8192 + floor(x[p * 3 + 2] / h) + 4096;
  const de = new Float64Array(np);
  for (let p = 0; p < np; p++) { const k = de[p] = llave(p); caja.set(k, (caja.get(k) ?? 0) + 1); }
  const gente = new Map(), sola = new Uint8Array(np), gotas = [];
  for (const k of caja.keys()) {
    let q = 0;
    for (let a = -1; a < 2; a++) for (let b = -1; b < 2; b++) for (let c = -1; c < 2; c++) q += caja.get(k + a * 67108864 + b * 8192 + c) ?? 0;
    gente.set(k, q);
  }
  const muros = cuerpos.filter((c) => c.solido).map((c) => {
    const q = new Cuerpo({ ...c, body: { rotation: () => ({ x: c.q[0], y: c.q[1], z: c.q[2], w: c.q[3] }), translation: () => v3(c.p), worldCom: () => v3(c.p), linvel: () => cero, angvel: () => cero } });
    q.pone();
    return q;
  });
  const llano = lamina(x, np, muros), { libre } = llano;
  for (let p = 0; p < np; p++) {
    if (gente.get(de[p]) < 9) {
      sola[p] = 1;
      if (!llano.debajo(p)) gotas.push(x[p * 3], x[p * 3 + 1], x[p * 3 + 2], 0.62 * dx);
      continue;
    }
    for (let a = 0; a < 3; a++) lo[a] = min(lo[a], x[p * 3 + a]), hi[a] = max(hi[a], x[p * 3 + a]);
  }
  const verts = [], caras = [];
  if (hi[0] > lo[0]) {
    // Only the blocks of 8 x 8 x 8 points that the liquid touches exist: a splash goes far and is nearly all air.
    const o = lo.map((q) => floor((q - R) * m1) * m - 3 * m), nb = hi.map((q, a) => ceil((q + R - o[a]) * m1 / 8) + 1), [, by, bz] = nb;
    const cual = new Int32Array(nb[0] * by * bz).fill(-1), bloques = [], R2 = R * R;
    const abre = (I, J, L) => { const k = (I * by + J) * bz + L; if (cual[k] < 0) cual[k] = bloques.length, bloques.push([I, J, L]); };
    for (let p = 0; p < np; p++) {
      if (sola[p]) continue;
      const q = [0, 1, 2].map((a) => (x[p * 3 + a] - o[a]) * m1), r = R * m1 + 2;
      for (let I = floor((q[0] - r) / 8); I <= (q[0] + r) / 8; I++) for (let J = floor((q[1] - r) / 8); J <= (q[1] + r) / 8; J++)
        for (let L = floor((q[2] - r) / 8); L <= (q[2] + r) / 8; L++) if (I >= 0 && J >= 0 && L >= 0 && I < nb[0] && J < by && L < bz) abre(I, J, L);
    }
    const N = bloques.length * 512, w = new Float32Array(N), cx = new Float32Array(N), cy = new Float32Array(N), cz = new Float32Array(N);
    const nodo = (i, j, l) => { const b = cual[((i >> 3) * by + (j >> 3)) * bz + (l >> 3)]; return b < 0 ? -1 : b * 512 + ((i & 7) << 6) + ((j & 7) << 3) + (l & 7); };
    // The six neighbours of every point, once: +x -x +y -y +z -z. -1 where there is only air.
    const ve = new Int32Array(N * 6), cada = (f) => bloques.forEach(([I, J, L], b) => { for (let c = 0; c < 512; c++) f(b * 512 + c, I * 8 + (c >> 6), J * 8 + (c >> 3 & 7), L * 8 + (c & 7)); });
    const fuera = (i, j, l) => i < 0 || j < 0 || l < 0 || i >= nb[0] * 8 || j >= by * 8 || l >= bz * 8;
    cada((k, i, j, l) => {
      const en = (a, b, c) => (fuera(a, b, c) ? -1 : nodo(a, b, c)), t = k * 6;
      ve[t] = (i & 7) < 7 ? k + 64 : en(i + 1, j, l); ve[t + 1] = i & 7 ? k - 64 : en(i - 1, j, l);
      ve[t + 2] = (j & 7) < 7 ? k + 8 : en(i, j + 1, l); ve[t + 3] = j & 7 ? k - 8 : en(i, j - 1, l);
      ve[t + 4] = (l & 7) < 7 ? k + 1 : en(i, j, l + 1); ve[t + 5] = l & 7 ? k - 1 : en(i, j, l - 1);
    });
    for (let p = 0; p < np; p++) {
      if (sola[p] || libre[p] === 2) continue;
      const X = x[p * 3] - o[0], Y = x[p * 3 + 1] - o[1], Z = x[p * 3 + 2] - o[2];
      const i1 = floor((X + R) * m1), j1 = floor((Y + R) * m1), l1 = floor((Z + R) * m1), j0 = ceil((Y - R) * m1), l0 = ceil((Z - R) * m1);
      for (let i = ceil((X - R) * m1); i <= i1; i++) for (let j = j0; j <= j1; j++) {
        const a = i * m - X, b = j * m - Y, q = R2 - a * a - b * b;
        if (q <= 0) continue;
        for (let l = l0, k = nodo(i, j, l0); l <= l1; l++, k = l & 7 ? k + 1 : nodo(i, j, l)) {
          const c = l * m - Z;
          let t = q - c * c;
          if (t <= 0) continue;
          t /= R2; t = t * t * t;
          w[k] += t; cx[k] -= t * a; cy[k] -= t * b; cz[k] -= t * c;
        }
      }
    }
    // Distance to where its neighbours are on average (Zhu and Bridson 2005).
    const f = w, r = 0.75 * dx;
    for (let k = 0; k < N; k++) f[k] = w[k] > 1e-4 ? sqrt(cx[k] ** 2 + cy[k] ** 2 + cz[k] ** 2) / w[k] - r : R;
    // Particles stop a little short of a wall; the liquid does not.
    // A puddle is as high as there is liquid at each spot.
    const alto = llano.alto(o, nb[0] * 8, by * 8, m, sola);
    if (alto) cada((k, i, j, l) => {
      const c = i * by * 8 + j, H = alto[c];
      if (H < -1 || i < 1 || j < 1 || i > nb[0] * 8 - 2 || j > by * 8 - 2) return;
      const q = (t) => (t < -1 ? H : t), a = (q(alto[c + by * 8]) - q(alto[c - by * 8])) / (2 * m), b = (q(alto[c + 1]) - q(alto[c - 1])) / (2 * m);
      f[k] = min(f[k], (o[2] + l * m - H) / sqrt(1 + a * a + b * b));
    });
    const muro = (X, Y, Z) => {
      let d = Z;
      for (const c of muros) {
        const a = X - c.p[0], b = Y - c.p[1], g = Z - c.p[2], T = c.R, L = c.f.lejos + 0.01;
        if (a * a + b * b + g * g < L * L) d = min(d, c.f.dist(T[0] * a + T[3] * b + T[6] * g, T[1] * a + T[4] * b + T[7] * g, T[2] * a + T[5] * b + T[8] * g));
      }
      return d;
    };
    const d = cx.fill(1), lista = [];
    cada((k, i, j, l) => {
      d[k] = muro(o[0] + i * m, o[1] + j * m, o[2] + l * m);
      if (d[k] < 0.45 * h) lista.push(k);
    });
    lista.sort((a, b) => d[b] - d[a] || a - b);
    const entra = 0.3 * h;
    for (const k of lista) {                         // from the liquid towards the wall, each takes after the one before
      if (d[k] < -1.6 * m - entra) { f[k] = max(f[k], m); continue; }
      let q = 0, t = 0;
      for (let s = k * 6; s < k * 6 + 6; s++) { const v = ve[s], g = v < 0 ? 0 : d[v] - d[k]; if (g > 0.2 * m) q += g * f[v], t += g; }
      if (t) f[k] = min(f[k], q / t);
      if (d[k] < -entra) f[k] = max(f[k], (-entra - d[k]));
    }
    const g = cy, u = (k) => (k < 0 ? R : f[k]);
    for (let v = 0; v < 2; v++) for (let a = 0; a < 6; a += 2) {
      for (let k = 0; k < N; k++) g[k] = 0.25 * (u(ve[k * 6 + a]) + u(ve[k * 6 + a + 1])) + 0.5 * f[k];
      f.set(g);
    }
    // Surface nets: one point in each cell the surface crosses, one face at each edge.
    const id = new Int32Array(N).fill(-1), E = [[0, 1, 0], [0, 2, 1], [0, 4, 2], [1, 3, 1], [1, 5, 2], [2, 3, 0], [2, 6, 2], [3, 7, 2], [4, 5, 0], [4, 6, 1], [5, 7, 1], [6, 7, 0]];
    const va = (k, a) => (k < 0 ? -1 : ve[k * 6 + a]), esq = new Int32Array(8);
    let nv = 0;
    cada((k, i, j, l) => {
      esq[0] = k; esq[1] = va(k, 0); esq[2] = va(k, 2); esq[3] = va(esq[1], 2);
      for (let c = 0; c < 4; c++) esq[c + 4] = va(esq[c], 4);
      let dentro = 0;
      for (let c = 0; c < 8; c++) { if (esq[c] < 0) return; if (f[esq[c]] < 0) dentro++; }
      if (!dentro || dentro === 8) return;
      const s = [0, 0, 0];
      let t = 0;
      for (const [a, b, eje] of E) {
        const p = f[esq[a]], q = f[esq[b]];
        if (p < 0 === q < 0) continue;
        for (let c = 0; c < 3; c++) s[c] += (a >> c & 1) + (c === eje ? p / (p - q) : 0);
        t++;
      }
      id[k] = nv++;
      verts.push(o[0] + (i + s[0] / t) * m, o[1] + (j + s[1] / t) * m, o[2] + (l + s[2] / t) * m);
    });
    for (let k = 0; k < N; k++) for (let a = 0; a < 3; a++) {
      const v = ve[k * 6 + a * 2], p = f[k] < 0;
      if (v < 0 || p === f[v] < 0) continue;
      const b = (a + 1) % 3 * 2 + 1, c = (a + 2) % 3 * 2 + 1, q = [va(va(k, b), c), va(k, c), k, va(k, b)].map((t) => (t < 0 ? -1 : id[t]));
      if (q.some((t) => t < 0)) continue;
      caras.push(...(p ? q : q.reverse()));
    }
    alisa(verts, caras);
    calma(verts, caras, h);
  }
  const P = Float32Array.from(verts), F = Uint32Array.from(caras), D = Float32Array.from(gotas);
  writeFileSync(sale, Buffer.concat([Uint32Array.of(P.length / 3, F.length / 4, D.length / 4), P, F, D].map((q) => Buffer.from(q.buffer))));
}

// What lies on the table as a film, and how high it is.
function lamina(x, np, muros) {
  const h = e.celda, lo = [-1.3, -1.3, 0].map((q) => floor(q / h) * h), n = lo.map((q) => ceil(1.3 / h) - floor(q / h)), libre = new Uint8Array(np);
  for (let p = 0; p < np; p++) for (let a = 0; a < 2; a++) { const q = (x[p * 3 + a] - lo[a]) / h; if (!(q > 3.5 && q < n[a] - 3.5)) libre[p] = 1; }
  const agua = { x, np, h, lo, n, libre, cuerpos: muros, _solido: Agua.prototype._solido }, ch = new Charco(agua);
  ch.separa();
  return { libre, debajo: (p) => x[p * 3 + 2] < BAJO * h && libre[p] !== 1 && ch.es[ch._col(p)] === 3, alto: ch.hay ? (o, nx, ny, m, sola) => {
    const suma = (R) => {
      const s = new Float32Array(nx * ny), R2 = R * R, uno = h * h * h / 8 * 4 / (Math.PI * R2 * R2 * R2 * R2);
      for (let p = 0; p < np; p++) {
        if (libre[p] === 1 || sola[p] || x[p * 3 + 2] > BAJO * h || ch.es[ch._col(p)] === 3) continue;
        const X = x[p * 3] - o[0], Y = x[p * 3 + 1] - o[1];
        for (let i = max(0, ceil((X - R) / m)); i <= min(nx - 1, (X + R) / m); i++) for (let j = max(0, ceil((Y - R) / m)); j <= min(ny - 1, (Y + R) / m); j++) {
          const q = R2 - (i * m - X) ** 2 - (j * m - Y) ** 2;
          if (q > 0) s[i * ny + j] += uno * q * q * q;
        }
      }
      return s;
    };
    const fino = suma(1.7 * h), ancho = suma(4.5 * h), lleno = new Float32Array(nx * ny), T = new Float32Array(nx * ny);
    // How deep, from far around but only where there is some; where it ends, from close by.
    for (let c = 0; c < lleno.length; c++) lleno[c] = min(1, fino[c] / (0.12 * h));
    const w = floor(3 * h / m), caja = (A) => {
      for (const s of [ny, 1]) {
        const B = new Float32Array(A.length), N = s === 1 ? ny : nx, M = s === 1 ? nx : ny, t = s === 1 ? ny : 1;
        for (let a = 0; a < M; a++) { let q = 0; for (let b = -w; b < N; b++) { if (b + w < N) q += A[a * t + (b + w) * s]; if (b - w - 1 >= 0) q -= A[a * t + (b - w - 1) * s]; if (b >= 0) B[a * t + b * s] = q / (2 * w + 1); } }
        A = B;
      }
      return A;
    };
    const ma = caja(caja(lleno)), an = caja(caja(fino));
    for (let c = 0; c < T.length; c++) {
      if (ancho[c] < 1e-7) { T[c] = -9; continue; }
      const t = min(HONDO * h, an[c] / max(ma[c], 0.02)), q = max(0, min(1, (fino[c] / max(t, 1e-5) - 0.1) / 0.6)), seco = 0.12 * h;
      T[c] = (t + seco) * sqrt(q * (2 - q)) - seco;
    }
    return T;
  } : () => null };
}

// The grain of the particles goes; the shape stays (Taubin 1995).
function alisa(v, caras) {
  const n = v.length / 3, s = new Float64Array(n * 3), c = new Uint8Array(n);
  for (const k of [0.5, -0.52, 0.5, -0.52, 0.5, -0.52, 0.5, -0.52]) {
    s.fill(0); c.fill(0);
    for (let i = 0; i < caras.length; i += 4) for (let a = 0; a < 4; a++) {
      const p = caras[i + a], q = caras[i + (a + 1) % 4];
      for (let u = 0; u < 3; u++) s[p * 3 + u] += v[q * 3 + u], s[q * 3 + u] += v[p * 3 + u];
      c[p]++; c[q]++;
    }
    for (let i = 0; i < n; i++) if (c[i]) for (let u = 0; u < 3; u++) v[i * 3 + u] += k * (s[i * 3 + u] / c[i] - v[i * 3 + u]);
  }
}

// Water at rest is a mirror, and in a mirror a tenth of a millimetre shows. What the
// surface is off its own smooth self by less than the solver can tell is not a wave.
// Only along what faces the same way, so that where it meets a wall stays an edge.
function calma(v, caras, h) {
  const n = v.length / 3, N = new Float64Array(n * 3), m = caras.length;
  for (let i = 0; i < m; i += 4) {
    const [a, b, c, d] = [0, 1, 2, 3].map((k) => caras[i + k] * 3), x = v[c] - v[a], y = v[c + 1] - v[a + 1], z = v[c + 2] - v[a + 2], X = v[d] - v[b], Y = v[d + 1] - v[b + 1], Z = v[d + 2] - v[b + 2];
    for (const k of [a, b, c, d]) N[k] += y * Z - z * Y, N[k + 1] += z * X - x * Z, N[k + 2] += x * Y - y * X;
  }
  for (let i = 0; i < n * 3; i += 3) { const l = sqrt(N[i] ** 2 + N[i + 1] ** 2 + N[i + 2] ** 2) || 1; N[i] /= l; N[i + 1] /= l; N[i + 2] /= l; }
  const de = new Int32Array(m), a = new Int32Array(m), W = new Float64Array(m), S = new Float64Array(n);
  let k = 0;
  for (let i = 0; i < m; i++) {
    const p = caras[i], q = caras[i & 3 ^ 3 ? i + 1 : i - 3], w = max(0, 1 - (1 - N[p * 3] * N[q * 3] - N[p * 3 + 1] * N[q * 3 + 1] - N[p * 3 + 2] * N[q * 3 + 2]) / 0.03);
    if (w) de[k] = p * 3, a[k] = q * 3, W[k++] = w, S[p] += w, S[q] += w;
  }
  const x = Float64Array.from(v), s = new Float64Array(n * 3);
  for (let t = 0; t < 120; t++) {
    s.fill(0);
    for (let i = 0; i < k; i++) {
      const p = de[i], q = a[i], w = W[i], X = w * (x[q] - x[p]), Y = w * (x[q + 1] - x[p + 1]), Z = w * (x[q + 2] - x[p + 2]);
      s[p] += X; s[p + 1] += Y; s[p + 2] += Z; s[q] -= X; s[q + 1] -= Y; s[q + 2] -= Z;
    }
    for (let i = 0; i < n; i++) if (S[i]) { const f = 0.7 / max(S[i], 4); for (let u = i * 3; u < i * 3 + 3; u++) x[u] += f * s[u]; }
  }
  for (let i = 0; i < n * 3; i += 3) {
    const d = (x[i] - v[i]) * N[i] + (x[i + 1] - v[i + 1]) * N[i + 1] + (x[i + 2] - v[i + 2]) * N[i + 2], q = max(0, min(1, (0.35 * h - (d < 0 ? -d : d)) / (0.2 * h)));
    for (let u = 0; u < 3; u++) v[i + u] += d * q * N[i + u];
  }
}

for (const c of e.cuadros) piel(c);
