// Liquids for ISyVG videos. They move by their own weight: nobody draws a drop.
//
// The liquid is kept as particles; a grid made anew around them at each step
// finds the pressure that lets them neither pile up nor cross what is solid
// (APIC after Jiang 2015; solid shares of a face after Batty 2007). A body in
// the liquid is part of that same solve, so it floats, sinks or is carried by
// its weight alone. Only + - * / and sqrt are used: same scene, same water,
// on any computer.

import { Charco } from "./charco.mjs";

const { min, max, floor, ceil, sqrt, abs, PI } = Math;
const G2 = 8;                      // particles in a full cell
const CELDAS = 9e6;                // the largest grid: about 1 GB
const TOPE = 6;                    // m/s: nothing that falls on a table throws a drop faster

// ------------------------------------------------------------ what is solid
// Each shape tells, in its own frame, how far a point is from its surface
// (negative inside) and which way is out.
class Esfera {
  constructor({ r }) { this.r = r; this.lejos = r; }
  dist(x, y, z) { return sqrt(x * x + y * y + z * z) - this.r; }
  fuera(x, y, z, o) { const m = sqrt(x * x + y * y + z * z) || 1; o[0] = x / m; o[1] = y / m; o[2] = z / m; }
}

class Caja {
  constructor({ medio }) { this.m = medio; this.lejos = sqrt(medio[0] ** 2 + medio[1] ** 2 + medio[2] ** 2); }
  dist(x, y, z) {
    const a = abs(x) - this.m[0], b = abs(y) - this.m[1], c = abs(z) - this.m[2];
    const p = max(a, 0), q = max(b, 0), r = max(c, 0);
    return sqrt(p * p + q * q + r * r) + min(max(a, b, c), 0);
  }
  fuera(x, y, z, o) {
    const a = abs(x) - this.m[0], b = abs(y) - this.m[1], c = abs(z) - this.m[2];
    const s = (v) => (v < 0 ? -1 : 1);
    if (max(a, b, c) <= 0) { o[0] = o[1] = o[2] = 0; const k = a >= b && a >= c ? 0 : b >= c ? 1 : 2; o[k] = s([x, y, z][k]); return; }
    const p = max(a, 0), q = max(b, 0), r = max(c, 0), m = sqrt(p * p + q * q + r * r);
    o[0] = s(x) * p / m; o[1] = s(y) * q / m; o[2] = s(z) * r / m;
  }
}

// Something turned on a wheel, hollow or not: `perfil` goes around its wall, [radius, height], from the axis to the axis.
class Torno {
  constructor({ perfil }) {
    this.perfil = perfil;
    const e = this.e = 0.0005, aire = 0.012;
    let R = 0, z0 = 1e9, z1 = -1e9;
    for (const [r, z] of perfil) R = max(R, r), z0 = min(z0, z), z1 = max(z1, z);
    this.lejos = sqrt(R * R + max(z0 * z0, z1 * z1));
    this.z0 = z0 - aire;
    const n = this.n = ceil((R + aire) / e) + 2, m = this.m = ceil((z1 - z0 + 2 * aire) / e) + 2;
    this.d = new Float32Array(n * m);
    for (let j = 0; j < m; j++) {
      const z = this.z0 + j * e;
      for (let i = 0; i < n; i++) {
        const r = i * e;
        let best = 1e9, dentro = false;
        for (let k = 1; k < perfil.length; k++) {
          const [ar, az] = perfil[k - 1], [br, bz] = perfil[k], er = br - ar, ez = bz - az;
          const t = max(0, min(1, ((r - ar) * er + (z - az) * ez) / max(er * er + ez * ez, 1e-18)));
          const x = r - ar - t * er, y = z - az - t * ez;
          best = min(best, x * x + y * y);
          // Counted from here outwards; the axis is not a wall.
          if (az > z !== bz > z && r < ar + (z - az) / (bz - az) * er) dentro = !dentro;
        }
        this.d[i * m + j] = (dentro ? -1 : 1) * sqrt(best);
      }
    }
  }
  // Weight, where its middle is and how it resists turning, all of the same matter.
  masa(densidad) {
    let m = 0, c = 0, a = 0, b = 0;
    const cada = (f) => { for (let i = 0; i < this.n; i++) for (let j = 0; j < this.m; j++) if (this.d[i * this.m + j] < 0) f(i * this.e, this.z0 + j * this.e, 2 * PI * i * this.e ** 3 * densidad); };
    cada((r, z, q) => { m += q; c += q * z; });
    c /= m;
    cada((r, z, q) => { a += q * (r * r / 2 + (z - c) ** 2); b += q * r * r; });
    return { m, c, i: [a, a, b] };
  }
  _en(r, z) {
    const a = r / this.e, b = (z - this.z0) / this.e;
    const x = max(0, min(a, this.n - 1.001)), y = max(0, min(b, this.m - 1.001));
    const i = floor(x), j = floor(y), f = x - i, g = y - j, d = this.d, k = i * this.m + j;
    this.r0 = d[k]; this.r1 = d[k + this.m]; this.s0 = d[k + 1]; this.s1 = d[k + this.m + 1]; this.f = f; this.g = g;
    const mas = a !== x || b !== y ? sqrt((a - x) ** 2 + (b - y) ** 2) * this.e : 0;
    return (this.r0 * (1 - f) + this.r1 * f) * (1 - g) + (this.s0 * (1 - f) + this.s1 * f) * g + mas;
  }
  dist(x, y, z) { return this._en(sqrt(x * x + y * y), z); }
  fuera(x, y, z, o) {
    const r = sqrt(x * x + y * y);
    this._en(r, z);
    const dr = (this.r1 - this.r0) * (1 - this.g) + (this.s1 - this.s0) * this.g, dz = (this.s0 - this.r0) * (1 - this.f) + (this.s1 - this.r1) * this.f;
    const m = sqrt(dr * dr + dz * dz) || 1, k = r > 1e-9 ? dr / m / r : 0;
    o[0] = x * k; o[1] = y * k; o[2] = dz / m;
  }
  // Radius of its hollow at a height: from the axis to the first wall. 0 where there is none.
  hueco(z) {
    if (this._en(0, z) <= 0) return 0;
    let r = 1e9, piso = false;
    for (let k = 1; k < this.perfil.length; k++) {
      const [ar, az] = this.perfil[k - 1], [br, bz] = this.perfil[k];
      if (az > z !== bz > z) r = min(r, ar + (z - az) / (bz - az) * (br - ar));
    }
    for (let j = 0, y = this.z0; y < z; y = this.z0 + ++j * this.e) if (this._en(0, y) < 0) piso = true;
    return piso && r < 1e8 ? r : 0;
  }
}

export const FORMAS = { esfera: Esfera, caja: Caja, torno: Torno };
export const sabe = (f) => f.tipo in FORMAS;

// A body as the liquid sees it. `pone` is called every time it may have moved.
export class Cuerpo {
  constructor(c) {
    this.id = c.id; this.f = new FORMAS[c.solido.tipo](c.solido); this.body = c.body; this.fijo = !!c.fijo;
    this.R = new Float64Array(9); this.p = [0, 0, 0]; this.com = [0, 0, 0]; this.v = [0, 0, 0]; this.w = [0, 0, 0];
    this.vieja = new Float64Array(12).fill(1e9); this.quieto = false;
    this.V = new Float64Array(6); this.Mi = new Float64Array(36); this.imp = new Float64Array(6);
  }
  pone() {
    const b = this.body, q = b.rotation(), p = b.translation(), c = b.worldCom(), v = b.linvel(), w = b.angvel(), R = this.R;
    giro(q, R);
    this.p = [p.x, p.y, p.z]; this.com = [c.x, c.y, c.z]; this.v = [v.x, v.y, v.z]; this.w = [w.x, w.y, w.z];
    let va = 0;
    for (let k = 0; k < 9; k++) va = max(va, abs(R[k] - this.vieja[k]) * this.f.lejos);
    for (let k = 0; k < 3; k++) va = max(va, abs(this.p[k] - this.vieja[9 + k]));
    this.quieto = va < 2e-5;
    if (!this.quieto) { this.vieja.set(R); this.vieja.set(this.p, 9); }
    return this.quieto;
  }
  // How it answers to a push, given what it leans on right now.
  responde(apoyos, dt, g) {
    const A = new Float64Array(36), V = this.V, b = this.body;
    if (this.fijo) { V.fill(0); this.Mi.fill(0); return; }
    const m = b.mass(), I = b.principalInertia(), q = b.rotation(), k = b.principalInertiaLocalFrame(), Q = new Float64Array(9);
    giro({ x: q.w * k.x + q.x * k.w + q.y * k.z - q.z * k.y, y: q.w * k.y - q.x * k.z + q.y * k.w + q.z * k.x,
      z: q.w * k.z + q.x * k.y - q.y * k.x + q.z * k.w, w: q.w * k.w - q.x * k.x - q.y * k.y - q.z * k.z }, Q);
    const J = [I.x, I.y, I.z];
    for (let i = 0; i < 3; i++) {
      A[i * 7] = m;
      for (let j = 0; j < 3; j++) for (let e = 0; e < 3; e++) A[(i + 3) * 6 + j + 3] += Q[i * 3 + e] * J[e] * Q[j * 3 + e];
    }
    const K = 3e4 * m, f = new Float64Array(6);
    for (const [x, n] of apoyos) {
      const r = [x[0] - this.com[0], x[1] - this.com[1], x[2] - this.com[2]];
      const l = [n[0], n[1], n[2], r[1] * n[2] - r[2] * n[1], r[2] * n[0] - r[0] * n[2], r[0] * n[1] - r[1] * n[0]];
      for (let i = 0; i < 6; i++) for (let j = 0; j < 6; j++) A[i * 6 + j] += K * l[i] * l[j];
    }
    invierte(A, this.Mi);
    f[2] = -m * g * dt;
    for (let i = 0; i < 6; i++) {
      let s = i < 3 ? this.v[i] : this.w[i - 3];
      for (let j = 0; j < 6; j++) s += this.Mi[i * 6 + j] * f[j];
      V[i] = s;
    }
  }
}

function giro({ x, y, z, w }, R) {
  R[0] = 1 - 2 * (y * y + z * z); R[1] = 2 * (x * y - w * z); R[2] = 2 * (x * z + w * y);
  R[3] = 2 * (x * y + w * z); R[4] = 1 - 2 * (x * x + z * z); R[5] = 2 * (y * z - w * x);
  R[6] = 2 * (x * z - w * y); R[7] = 2 * (y * z + w * x); R[8] = 1 - 2 * (x * x + y * y);
}

function invierte(A, B) {
  B.fill(0);
  for (let i = 0; i < 6; i++) B[i * 7] = 1;
  for (let c = 0; c < 6; c++) {
    let p = c;
    for (let i = c + 1; i < 6; i++) if (abs(A[i * 6 + c]) > abs(A[p * 6 + c])) p = i;
    for (let j = 0; j < 6; j++) { [A[c * 6 + j], A[p * 6 + j]] = [A[p * 6 + j], A[c * 6 + j]]; [B[c * 6 + j], B[p * 6 + j]] = [B[p * 6 + j], B[c * 6 + j]]; }
    const d = 1 / A[c * 7];
    for (let j = 0; j < 6; j++) A[c * 6 + j] *= d, B[c * 6 + j] *= d;
    for (let i = 0; i < 6; i++) {
      const k = A[i * 6 + c];
      if (i === c || k === 0) continue;
      for (let j = 0; j < 6; j++) A[i * 6 + j] -= k * A[c * 6 + j], B[i * 6 + j] -= k * B[c * 6 + j];
    }
  }
}

// ---------------------------------------------------------------- the liquid
export class Agua {
  // liquido: {densidad, tension, roce}; celda in m
  constructor({ liquido, celda }, cuerpos, g) {
    this.l = liquido; this.h = celda; this.g = g;
    this.cuerpos = cuerpos.filter((c) => c.solido).map((c) => new Cuerpo(c));
    this.N = 0; this.nact = 0; this.nl = 0; this.version = 0;
    this.act = new Int32Array(1024); this.liq = new Int32Array(0);
    this.crece(0);
    this.pasos = 0; this.vueltas = 0;
    this._o = [0, 0, 0];
    this.charco = new Charco(this);
  }

  // The grid is only where the liquid is, and goes with it. Drops that fly past its edge go on by themselves and come back in if it reaches them.
  ventana() {
    const { x, np, h } = this, lo = [], n = [], q = this._q ??= new Float32Array(4096);
    const paso = max(1, ceil(np / 4000)), m = floor((np - 1) / paso) + 1;
    for (let a = 0; a < 3; a++) {
      for (let k = 0; k < m; k++) q[k] = x[k * paso * 3 + a];
      const o = q.subarray(0, m).sort();
      const i = floor(max(a === 2 ? 0 : -1.2, o[floor(m * 0.002)]) / h) - (a === 2 ? 4 : 16), j = ceil(min(1.2, o[min(m - 1, ceil(m * 0.998))]) / h) + 16;
      lo.push(i); n.push(j - i);
    }
    n[2] = min(n[2], floor(CELDAS / (n[0] * n[1])));
    // It does not move for little.
    if (this.N && [0, 1, 2].every((a) => lo[a] >= this.i0[a] && lo[a] - this.i0[a] < 24 && lo[a] + n[a] <= this.i0[a] + this.n[a] + 6 && lo[a] + n[a] > this.i0[a] + this.n[a] - 24)) return;
    if (this.N) for (let t = 0; t < this.nact; t++) this._limpia(this.act[t]);
    this.nact = 0; this.version++;
    this.i0 = lo; this.lo = lo.map((k) => k * h); this.n = n; this.s = [n[1] * n[2], n[2], 1];
    const N = n[0] * n[1] * n[2];
    if (N > this.N) this._reserva(ceil(N * 1.15));
  }

  _reserva(N) {
    this.N = N;
    const tres = (T) => [new T(N), new T(N), new T(N)];
    this.u = tres(Float32Array); this.w = tres(Float32Array); this.vale = tres(Uint8Array);
    this.d = [...tres(Float32Array), new Float32Array(N)];         // distance to what is solid: faces, middle
    this.de = [...tres(Int8Array), new Int8Array(N)];              // and whose it is
    this.dq = [...tres(Float32Array), new Float32Array(N)]; this.deq = [...tres(Int8Array), new Int8Array(N)];
    this.sello = new Int32Array(N);                                // the same, of what stays still, kept
    this.phi = new Float32Array(N); this.lleno = new Float32Array(N); this.c = new Float32Array(N); this.kap = new Float32Array(N);
    this.t2 = new Float32Array(N); this.gx = tres(Float32Array);
    this.num = new Int32Array(N).fill(-1); this.pg = new Float32Array(N);
    this.marca = new Uint8Array(N); this.cuenta = new Int32Array(N + 1);
  }

  _limpia(k) {
    this.marca[k] = 0; this.phi[k] = 1; this.lleno[k] = 0; this.num[k] = -1;
    for (let a = 0; a < 3; a++) this.u[a][k] = 0, this.w[a][k] = 0, this.vale[a][k] = 0;
  }

  crece(n) {
    const de = (a, k) => { const b = new Float32Array(n * k); if (a) b.set(a.subarray(0, b.length)); return b; };
    this.x = de(this.x, 3); this.v = de(this.v, 3); this.C = de(this.C, 9);
    const l = new Uint8Array(n); if (this.libre) l.set(this.libre.subarray(0, n)); this.libre = l;    // 1: a drop that left the grid, 2: a film on the table
    this.np = n;
  }

  // Fill the hollow of a vessel up to a height in its own frame.
  sirve(id, nivel) {
    const c = this.cuerpos.find((q) => q.id === id), t = c.f, e = this.h / 2;
    c.pone();
    const pts = [];
    let semilla = 12345;
    const azar = () => (semilla = (Math.imul(semilla, 1103515245) + 12345) & 0x7fffffff) / 0x7fffffff - 0.5;
    for (let z = t.z0 + e / 2; z < nivel; z += e) {
      const r = t.hueco(z);
      if (!r) continue;
      const k = ceil(r / e);
      for (let i = -k; i <= k; i++) for (let j = -k; j <= k; j++) {
        const x = (i + 0.5 + azar() * 0.6) * e, y = (j + 0.5 + azar() * 0.6) * e, zz = min(nivel, z + azar() * 0.6 * e);
        if (x * x + y * y < r * r && t.dist(x, y, zz) > 0.1 * this.h) pts.push(x, y, zz);
      }
    }
    const a = this.np, m = pts.length / 3, R = c.R;
    this.crece(a + m);
    for (let k = 0; k < m; k++) for (let i = 0; i < 3; i++)
      this.v[(a + k) * 3 + i] = c.v[i], this.x[(a + k) * 3 + i] = R[i * 3] * pts[k * 3] + R[i * 3 + 1] * pts[k * 3 + 1] + R[i * 3 + 2] * pts[k * 3 + 2] + c.p[i];
  }

  // How fast it goes, all but the few drops that fly ahead: those need no small steps.
  rapido() {
    const { v, libre, np } = this, c = this._ra ??= new Int32Array(256);
    c.fill(0);
    let n = 0, m = 0;
    for (let p = 0; p < np; p++) if (libre[p] !== 1) n++, c[min(255, floor(sqrt(v[p * 3] ** 2 + v[p * 3 + 1] ** 2 + v[p * 3 + 2] ** 2) * 20))]++;
    for (let k = 255, q = 0; k >= 0 && !m; k--) if ((q += c[k]) > n * 0.003) m = ((k + 1) / 20) ** 2;
    for (const c of this.cuerpos) m = max(m, (sqrt(c.v[0] ** 2 + c.v[1] ** 2 + c.v[2] ** 2) + sqrt(c.w[0] ** 2 + c.w[1] ** 2 + c.w[2] ** 2) * c.f.lejos) ** 2);
    m = sqrt(m);
    this.tope = min(TOPE, 2 * m + 0.5);               // a drop is thrown faster than what hits the liquid, not much faster
    return m;
  }

  // ------------------------------------------------------------------ solids
  _solido(x, y, z, cuales) {
    let d = z, de = -1;
    if (cuales === 2) d = 1;
    for (let k = 0; k < this.cuerpos.length; k++) {
      const c = this.cuerpos[k];
      if (cuales && (cuales === 1) !== c.quieto) continue;
      const a = x - c.p[0], b = y - c.p[1], e = z - c.p[2], m = c.f.lejos + 0.01;
      if (a * a + b * b + e * e > m * m) continue;
      const R = c.R, q = c.f.dist(R[0] * a + R[3] * b + R[6] * e, R[1] * a + R[4] * b + R[7] * e, R[2] * a + R[5] * b + R[8] * e);
      if (q < d) d = q, de = k;
    }
    this.quien = de;
    return d;
  }

  _fuera(k, x, y, z, o) {
    if (k < 0) { o[0] = o[1] = 0; o[2] = 1; return; }
    const c = this.cuerpos[k], R = c.R, a = x - c.p[0], b = y - c.p[1], e = z - c.p[2];
    c.f.fuera(R[0] * a + R[3] * b + R[6] * e, R[1] * a + R[4] * b + R[7] * e, R[2] * a + R[5] * b + R[8] * e, o);
    const p = o[0], q = o[1], r = o[2];
    o[0] = R[0] * p + R[1] * q + R[2] * r; o[1] = R[3] * p + R[4] * q + R[5] * r; o[2] = R[6] * p + R[7] * q + R[8] * r;
  }

  _solidos() {
    const { h, lo, d, de, dq, deq, act, nact, sello } = this, [sx, sy] = this.s, hay = this.cuerpos.some((c) => !c.quieto);
    for (let t = 0; t < nact; t++) {
      const k = act[t], i = (k / sx) | 0, j = ((k - i * sx) / sy) | 0, l = k - i * sx - j * sy;
      const x = lo[0] + i * h, y = lo[1] + j * h, z = lo[2] + l * h, m = h / 2;
      if (sello[k] !== this.version) {
        sello[k] = this.version;
        dq[0][k] = this._solido(x, y + m, z + m, 1); deq[0][k] = this.quien;
        dq[1][k] = this._solido(x + m, y, z + m, 1); deq[1][k] = this.quien;
        dq[2][k] = this._solido(x + m, y + m, z, 1); deq[2][k] = this.quien;
        dq[3][k] = this._solido(x + m, y + m, z + m, 1); deq[3][k] = this.quien;
      }
      for (let a = 0; a < 4; a++) {
        d[a][k] = dq[a][k]; de[a][k] = deq[a][k];
        if (!hay) continue;
        const q = this._solido(x + (a === 0 ? 0 : m), y + (a === 1 ? 0 : m), z + (a === 2 ? 0 : m), 2);
        if (q < d[a][k]) d[a][k] = q, de[a][k] = this.quien;
      }
    }
  }

  // ------------------------------------------------------------ one step, first half
  // apoyos(id): what a body leans on, [[point, direction], ...]
  empuja(dt, apoyos) {
    // What moved, and what it does under its own weight.
    const antes = this.cuerpos.map((c) => c.quieto);
    this.cuerpos.forEach((c) => (c.pone(), c.responde(apoyos(c.id), dt, this.g)));
    if (this.cuerpos.some((c, k) => c.quieto !== antes[k]) || !this.version) this.version++;
    if (this.pasos++ % 8 === 0) this.ventana(), this._entran(), this._ordena(), this._aparta();
    const { h, lo, x, v, C, u, w, vale, s, marca, phi, lleno, libre, d, np } = this, h1 = 1 / h, [sx, sy] = s;
    this.charco.separa();
    // The cells around the liquid.
    for (let t = 0; t < this.nact; t++) this._limpia(this.act[t]);
    let n = 0, ultima = -1, act = this.act;
    for (let p = 0; p < np; p++) {
      if (libre[p]) continue;
      const i = floor((x[p * 3] - lo[0]) * h1), j = floor((x[p * 3 + 1] - lo[1]) * h1), l = floor((x[p * 3 + 2] - lo[2]) * h1), k = i * sx + j * sy + l;
      if (k === ultima) continue;
      ultima = k;
      if (marca[k] === 2) continue;
      if (n + 27 > act.length) { const b = new Int32Array(act.length * 2); b.set(act); act = this.act = b; }
      for (let a = -1; a < 2; a++) for (let b = -1; b < 2; b++) for (let c = -1; c < 2; c++) {
        const q = k + a * sx + b * sy + c;
        if (!marca[q]) marca[q] = 1, act[n++] = q, phi[q] = 1;
      }
      marca[k] = 2;
    }
    this.nact = n;
    this._solidos();
    // Particles to faces.
    const r = 0.52 * h;
    for (let p = 0; p < np; p++) {
      if (libre[p]) continue;
      const X = (x[p * 3] - lo[0]) * h1, Y = (x[p * 3 + 1] - lo[1]) * h1, Z = (x[p * 3 + 2] - lo[2]) * h1;
      const i0 = floor(X), j0 = floor(Y), l0 = floor(Z), i1 = floor(X - 0.5), j1 = floor(Y - 0.5), l1 = floor(Z - 0.5);
      for (let a = 0; a < 3; a++) {
        const i = a === 0 ? i0 : i1, j = a === 1 ? j0 : j1, l = a === 2 ? l0 : l1;
        const fx = X - i - (a === 0 ? 0 : 0.5), fy = Y - j - (a === 1 ? 0 : 0.5), fz = Z - l - (a === 2 ? 0 : 0.5);
        const ua = u[a], wa = w[a], c = p * 9 + a * 3, cx = C[c] * h, cy = C[c + 1] * h, cz = C[c + 2] * h, k = i * sx + j * sy + l;
        const b = v[p * 3 + a] - fx * cx - fy * cy - fz * cz, gx = 1 - fx, gy = 1 - fy, gz = 1 - fz;
        let q = gx * gy * gz; ua[k] += q * b; wa[k] += q;
        q = gx * gy * fz; ua[k + 1] += q * (b + cz); wa[k + 1] += q;
        q = gx * fy * gz; ua[k + sy] += q * (b + cy); wa[k + sy] += q;
        q = gx * fy * fz; ua[k + sy + 1] += q * (b + cy + cz); wa[k + sy + 1] += q;
        q = fx * gy * gz; ua[k + sx] += q * (b + cx); wa[k + sx] += q;
        q = fx * gy * fz; ua[k + sx + 1] += q * (b + cx + cz); wa[k + sx + 1] += q;
        q = fx * fy * gz; ua[k + sx + sy] += q * (b + cx + cy); wa[k + sx + sy] += q;
        q = fx * fy * fz; ua[k + sx + sy + 1] += q * (b + cx + cy + cz); wa[k + sx + sy + 1] += q;
      }
      // Middles: how full, and how far from the liquid (in cells).
      const fx = X - i1 - 0.5, fy = Y - j1 - 0.5, fz = Z - l1 - 0.5;
      for (let c = 0; c < 8; c++) {
        const a = c >> 2, b = c >> 1 & 1, e = c & 1, k = (i1 + a) * sx + (j1 + b) * sy + l1 + e, ex = a - fx, ey = b - fy, ez = e - fz;
        lleno[k] += (1 - abs(ex)) * (1 - abs(ey)) * (1 - abs(ez));
        const q = ex * ex + ey * ey + ez * ez;
        if (q < phi[k]) phi[k] = q;
      }
    }
    const caida = this.g * dt;
    for (let t = 0; t < n; t++) {
      const k = act[t];
      for (let a = 0; a < 3; a++) if (w[a][k] > 1e-6) u[a][k] /= w[a][k], vale[a][k] = 1;
      phi[k] = min(sqrt(phi[k]) - r * h1, 0.9);
      if (d[3][k] < 0 && phi[k] < 0.5) phi[k] = min(phi[k], -0.1);       // the liquid goes on into the wall
    }
    // Faces no particle reaches, by a wall, go as those next to them; all of them fall.
    this._extiende(2);
    for (let t = 0; t < n; t++) { const k = act[t]; u[2][k] -= caida; vale[0][k] = vale[1][k] = vale[2][k] = 0; }
    this._presion(dt);
    this._extiende(3);
    this._recoge();
    this.charco.empuja(dt);
  }

  _presion(dt) {
    const { h, u, w, vale, s, act, nact, phi, lleno, num, pg, d, de, cuerpos, l } = this, area = h * h;
    const abre = (a, k) => { const q = 0.5 + d[a][k] / h; return q > 0.99 ? 1 : q < 0.1 ? 0 : q; };
    // Between liquid and a cell with none there is no way through a wall, however the face is cut.
    // Nor out of a cell with its middle inside one: the other side of a thin glass is not a way out.
    const pasa = (a, f, k, v) => (num[v] < 0 && (d[3][v] < 0.05 * h || d[3][k] < 0 || d[a][f] < 0) ? 0 : abre(a, f));
    // What its surface presses there.
    const jala = (k, v, a, o) => l.tension * (this.kap[k] * (1 - o) + this.kap[v] * o);
    let n = 0;
    if (this.liq.length < nact) this.liq = new Int32Array(nact * 2);
    const liq = this.liq;
    for (let t = 0; t < nact; t++) {
      const k = act[t];
      // By a wall few particles fit: there a cell is full with less.
      if (phi[k] >= 0 && d[3][k] < 0.7 * h && lleno[k] > 0.4 * G2 * max(0.15, min(1, 0.5 + d[3][k] / h))) phi[k] = -0.1;
      if (phi[k] < 0 && (this.marca[k] === 2 || lleno[k] > 1) && d[3][k] > -0.6 * h &&
        abre(0, k) + abre(1, k) + abre(2, k) + abre(0, k + s[0]) + abre(1, k + s[1]) + abre(2, k + 1) > 0) liq[n++] = k;
    }
    this.nl = n;
    if (!n) return this._sueltas();
    liq.subarray(0, n).sort();
    for (let i = 0; i < n; i++) num[liq[i]] = i;
    if (l.tension) this._curva();
    // One equation per cell.
    if (!this.diag || this.diag.length < n) {
      const m = ceil(n * 1.3);
      for (const k of ["diag", "b", "pr", "rr", "zz", "dd", "qq", "mic", "cx", "cy", "cz"]) this[k] = new Float64Array(m);
      this.ve = new Int32Array(m * 6); this.sale = new Uint8Array(m); this.cola = new Int32Array(m);
    }
    const { diag, b, pr, rr, zz, dd, qq, mic, cx, cy, cz, ve, lo, sale, cola } = this, mas = [cx, cy, cz], co = dt * h / l.densidad;
    const ata = cuerpos.map(() => ({ i: [], j: [] }));                 // cell, its hold on the body (6)
    const [sx, sy] = s, F = new Float64Array(6), xf = [0, 0, 0];
    for (let i = 0; i < n; i++) {
      const k = liq[i], I = (k / sx) | 0, J = ((k - I * sx) / sy) | 0, L = k - I * sx - J * sy, xc = [lo[0] + (I + 0.5) * h, lo[1] + (J + 0.5) * h, lo[2] + (L + 0.5) * h];
      let di = 0, div = 0, toca = -2;
      sale[i] = 0;
      for (let a = 0; a < 3; a++) for (let c = 0; c < 2; c++) {
        const f = k + c * s[a], v = c ? k + s[a] : k - s[a], sg = c ? 1 : -1, A = pasa(a, f, k, v), nv = num[v];
        ve[i * 6 + a * 2 + c] = nv;
        div += sg * A * u[a][f] * area;
        if (A < 1) {
          const q = de[a][f];
          if (q >= 0 && !cuerpos[q].fijo) {
            const e = cuerpos[q].com, S = sg * (1 - A) * area;
            xf[0] = xc[0] - e[0]; xf[1] = xc[1] - e[1]; xf[2] = xc[2] - e[2]; xf[a] += sg * h / 2;
            const at = ata[q];
            if (toca !== q) at.i.push(i), at.j.push(0, 0, 0, 0, 0, 0), toca = q;
            const o = at.j.length - 6;
            at.j[o + a] += S;
            // r x e_a
            at.j[o + 3 + (a + 1) % 3] += S * xf[(a + 2) % 3];
            at.j[o + 3 + (a + 2) % 3] -= S * xf[(a + 1) % 3];
          }
        }
        let m = co * A;
        if (nv < 0 && A > 0) {
          const o = max(0.1, min(1, phi[k] / (phi[k] - max(phi[v], 1e-3))));
          m /= o;
          sale[i] = 1;
          if (l.tension) div -= m * jala(k, v, a, o);
        }
        di += m;
        if (c) mas[a][i] = nv < 0 ? 0 : m;
      }
      diag[i] = di || 1e-30;
      const cabe = max(0.3, min(1, 0.5 + d[3][k] / h));
      const de_mas = min(0.5, lleno[k] / G2 / cabe - 1.04);
      b[i] = -div + (de_mas > 0 && di ? de_mas * 0.12 * h * area / dt : 0);
      pr[i] = pg[k];
    }
    const agarra = ata.map(({ i, j }, q) => ({ i: Int32Array.from(i), j: Float64Array.from(j), c: cuerpos[q] })).filter((q) => q.i.length);
    // A pocket shut on all sides has nowhere to go: there what comes in has to be what goes out.
    for (let i = 0; i < n; i++) {
      if (sale[i]) continue;
      let m = 0, abierta = false, q = 0;
      cola[m++] = i; sale[i] = 2;
      for (let t = 0; t < m; t++) for (let e = 0; e < 6; e++) {
        const j = cola[t], v = ve[j * 6 + e];
        q += e ? 0 : b[j];
        if (v < 0 || !(e & 1 ? mas[e >> 1][j] : mas[e >> 1][v])) continue;
        if (sale[v] === 1) abierta = true;
        else if (!sale[v]) sale[v] = 2, cola[m++] = v;
      }
      if (abierta) for (let t = 0; t < m; t++) sale[cola[t]] = 1;
      else for (let t = 0; t < m; t++) b[cola[t]] -= q / m;
    }
    // Nor does it hold a body up: a bit caught under a foot would lift the table.
    for (const { i, j } of agarra) for (let t = 0; t < i.length; t++) if (sale[i[t]] === 2) j.fill(0, t * 6, t * 6 + 6);
    for (const { i, j, c } of agarra) for (let t = 0; t < i.length; t++) {
      let q = 0;
      for (let e = 0; e < 6; e++) q += j[t * 6 + e] * c.V[e];
      b[i[t]] -= q;
    }
    const aplica = (p, o) => {
      for (let i = 0; i < n; i++) {
        const t = i * 6, a = ve[t], b1 = ve[t + 1], c = ve[t + 2], e = ve[t + 3], f = ve[t + 4], g = ve[t + 5];
        let q = diag[i] * p[i];
        if (a >= 0) q -= cx[a] * p[a];
        if (b1 >= 0) q -= cx[i] * p[b1];
        if (c >= 0) q -= cy[c] * p[c];
        if (e >= 0) q -= cy[i] * p[e];
        if (f >= 0) q -= cz[f] * p[f];
        if (g >= 0) q -= cz[i] * p[g];
        o[i] = q;
      }
      for (const { i, j, c } of agarra) {
        F.fill(0);
        for (let t = 0; t < i.length; t++) for (let e = 0; e < 6; e++) F[e] += j[t * 6 + e] * p[i[t]];
        const V = [0, 0, 0, 0, 0, 0];
        for (let e = 0; e < 6; e++) for (let f = 0; f < 6; f++) V[e] += c.Mi[e * 6 + f] * F[f] * dt;
        for (let t = 0; t < i.length; t++) { let q = 0; for (let e = 0; e < 6; e++) q += j[t * 6 + e] * V[e]; o[i[t]] += q; }
      }
    };
    // Modified incomplete Cholesky (Bridson).
    for (let i = 0; i < n; i++) {
      const a = ve[i * 6], c = ve[i * 6 + 2], f = ve[i * 6 + 4];
      let e = diag[i];
      if (a >= 0) { const q = cx[a] * mic[a]; e -= q * q + 0.97 * cx[a] * (cy[a] + cz[a]) * mic[a] * mic[a]; }
      if (c >= 0) { const q = cy[c] * mic[c]; e -= q * q + 0.97 * cy[c] * (cx[c] + cz[c]) * mic[c] * mic[c]; }
      if (f >= 0) { const q = cz[f] * mic[f]; e -= q * q + 0.97 * cz[f] * (cx[f] + cy[f]) * mic[f] * mic[f]; }
      if (e < 0.25 * diag[i]) e = diag[i];
      mic[i] = 1 / sqrt(e);
    }
    const alivia = () => {
      for (let i = 0; i < n; i++) {
        const a = ve[i * 6], c = ve[i * 6 + 2], f = ve[i * 6 + 4];
        let t = rr[i];
        if (a >= 0) t += cx[a] * mic[a] * qq[a];
        if (c >= 0) t += cy[c] * mic[c] * qq[c];
        if (f >= 0) t += cz[f] * mic[f] * qq[f];
        qq[i] = t * mic[i];
      }
      for (let i = n - 1; i >= 0; i--) {
        const a = ve[i * 6 + 1], c = ve[i * 6 + 3], f = ve[i * 6 + 5];
        let t = qq[i];
        if (a >= 0) t += cx[i] * mic[i] * zz[a];
        if (c >= 0) t += cy[i] * mic[i] * zz[c];
        if (f >= 0) t += cz[i] * mic[i] * zz[f];
        zz[i] = t * mic[i];
      }
    };
    aplica(pr, qq);
    let rz = 0;
    for (let i = 0; i < n; i++) rr[i] = b[i] - qq[i];
    alivia();
    for (let i = 0; i < n; i++) dd[i] = zz[i], rz += rr[i] * zz[i];
    // Good enough: no cell gains or loses more than this share of itself in a step.
    const meta = 2e-4 * h * area / dt;
    let it = 0;
    for (; it < 200; it++) {
      let peor = 0;
      for (let i = 0; i < n; i++) peor = max(peor, abs(rr[i]));
      if (peor < meta) break;
      aplica(dd, qq);
      let q = 0;
      for (let i = 0; i < n; i++) q += dd[i] * qq[i];
      if (!(q > 0)) break;
      const al = rz / q;
      for (let i = 0; i < n; i++) pr[i] += al * dd[i], rr[i] -= al * qq[i];
      alivia();
      let z = 0;
      for (let i = 0; i < n; i++) z += rr[i] * zz[i];
      const be = z / rz;
      rz = z;
      for (let i = 0; i < n; i++) dd[i] = zz[i] + be * dd[i];
    }
    this.vueltas += it;
    for (let t = 0; t < nact; t++) pg[act[t]] = 0;
    // Speed the pressure gives to every face, and to the bodies.
    const k1 = dt / (l.densidad * h);
    for (let i = 0; i < n; i++) {
      const k = liq[i];
      pg[k] = pr[i];
      for (let a = 0; a < 3; a++) for (let c = 0; c < 2; c++) {
        const f = k + c * s[a], v = c ? k + s[a] : k - s[a], nv = num[v];
        if (nv >= 0 && c) continue;                       // that one is seen from the other side
        if (pasa(a, f, k, v) < 0.25) continue;                // a slit says little of how the liquid goes
        if (nv >= 0) u[a][f] -= k1 * (pr[i] - pr[nv]);
        else {
          const o = max(0.1, min(1, phi[k] / (phi[k] - max(phi[v], 1e-3)))), ps = l.tension ? jala(k, v, a, o) : 0;
          u[a][f] += (c ? 1 : -1) * k1 * (pr[i] - ps) / o;
        }
        vale[a][f] = 1;
      }
    }
    this.cuerpos.forEach((c) => c.imp.fill(0));
    for (const { i, j, c } of agarra) for (let t = 0; t < i.length; t++) for (let e = 0; e < 6; e++) c.imp[e] += j[t * 6 + e] * pr[i[t]] * dt;
    this._sueltas();
  }

  _sueltas() {       // drops and sheets thinner than a cell keep their own speed
    const { act, nact, w, vale, d, h, num, s } = this;
    for (let t = 0; t < nact; t++) for (let a = 0, k = act[t]; a < 3; a++) if (num[k] < 0 && num[k - s[a]] < 0 && w[a][k] > 0 && d[a][k] > -0.45 * h) vale[a][k] = 1;
  }

  // How curved the surface is at each cell, 1/m; a drop is positive.
  _curva() {
    const { act, nact, s, c, kap, lleno, d, h, marca } = this, ls = [0, 1, 2];
    const { t2, gx } = this;
    for (let t = 0; t < nact; t++) {
      const k = act[t], cabe = 0.5 + d[3][k] / h;
      c[k] = cabe > 0.35 ? min(1, lleno[k] / G2 / min(1, cabe)) : -1;
    }
    for (let v = 0; v < 2; v++) {                      // the wall takes the liquid that is by its side
      for (let t = 0; t < nact; t++) {
        const k = act[t];
        t2[k] = c[k];
        if (c[k] >= 0) continue;
        let q = 0, m = 0;
        for (const a of ls) for (const e of [k - s[a], k + s[a]]) if (marca[e] && c[e] >= 0) q += c[e], m++;
        if (m) t2[k] = q / m;
      }
      for (let t = 0; t < nact; t++) c[act[t]] = t2[act[t]];
    }
    for (let t = 0; t < nact; t++) if (c[act[t]] < 0) c[act[t]] = 0;
    for (let v = 0; v < 2; v++) for (const a of ls) {
      for (let t = 0; t < nact; t++) { const k = act[t], p = marca[k - s[a]] ? c[k - s[a]] : 0, q = marca[k + s[a]] ? c[k + s[a]] : 0; t2[k] = 0.25 * (p + q) + 0.5 * c[k]; }
      for (let t = 0; t < nact; t++) c[act[t]] = t2[act[t]];
    }
    for (let t = 0; t < nact; t++) {
      const k = act[t];
      let m = 1e-6;
      for (const a of ls) { const q = (marca[k + s[a]] ? c[k + s[a]] : 0) - (marca[k - s[a]] ? c[k - s[a]] : 0); gx[a][k] = q; m += q * q; }
      m = sqrt(m);
      t2[k] = m;
      for (const a of ls) gx[a][k] /= m;
    }
    for (let t = 0; t < nact; t++) {
      const k = act[t];
      let q = 0;
      for (const a of ls) q -= (marca[k + s[a]] ? gx[a][k + s[a]] : gx[a][k]) - (marca[k - s[a]] ? gx[a][k - s[a]] : gx[a][k]);
      // Where there is no clear way out there is no curve to tell.
      kap[k] = t2[k] > 0.08 ? max(-1, min(1, q / 2)) / h : 0;
    }
  }

  _extiende(veces) {
    const { act, nact, u, vale, s, marca } = this;
    const lista = this._ex ??= [];
    for (let a = 0; a < 3; a++) {
      const ua = u[a], va = vale[a];
      for (let v = 2; v < 2 + veces; v++) {
        lista.length = 0;
        for (let t = 0; t < nact; t++) {
          const k = act[t];
          if (va[k]) continue;
          let q = 0, m = 0;
          for (let e = 0; e < 3; e++) {
            const p = k - s[e], r = k + s[e];
            if (marca[p] && va[p]) q += ua[p], m++;
            if (marca[r] && va[r]) q += ua[r], m++;
          }
          if (m) lista.push(k, q / m);
        }
        for (let t = 0; t < lista.length; t += 2) ua[lista[t]] = lista[t + 1], va[lista[t]] = v;
      }
    }
  }

  // Speed at a point for each axis, and how it changes around, from the faces.
  _recoge() {
    const { np, x, v, C, u, vale, lo, h, s: [sx, sy], libre, tope } = this, h1 = 1 / h, gira = tope / h;
    for (let p = 0; p < np; p++) {
      if (libre[p]) continue;
      const X = (x[p * 3] - lo[0]) * h1, Y = (x[p * 3 + 1] - lo[1]) * h1, Z = (x[p * 3 + 2] - lo[2]) * h1;
      for (let a = 0; a < 3; a++) {
        const qx = X - (a === 0 ? 0 : 0.5), qy = Y - (a === 1 ? 0 : 0.5), qz = Z - (a === 2 ? 0 : 0.5), i = floor(qx), j = floor(qy), l = floor(qz);
        const fx = qx - i, fy = qy - j, fz = qz - l, gx = 1 - fx, gy = 1 - fy, gz = 1 - fz, k = i * sx + j * sy + l, ua = u[a], va = vale[a], c = p * 9 + a * 3;
        if (va[k] && va[k + 1] && va[k + sy] && va[k + sy + 1] && va[k + sx] && va[k + sx + 1] && va[k + sx + sy] && va[k + sx + sy + 1]) {
          const a0 = ua[k], a1 = ua[k + 1], a2 = ua[k + sy], a3 = ua[k + sy + 1], b0 = ua[k + sx], b1 = ua[k + sx + 1], b2 = ua[k + sx + sy], b3 = ua[k + sx + sy + 1];
          const m0 = a0 * gz + a1 * fz, m1 = a2 * gz + a3 * fz, m2 = b0 * gz + b1 * fz, m3 = b2 * gz + b3 * fz, n0 = m0 * gy + m1 * fy, n1 = m2 * gy + m3 * fy;
          v[p * 3 + a] = n0 * gx + n1 * fx;
          C[c] = (n1 - n0) * h1;
          C[c + 1] = ((m1 - m0) * gx + (m3 - m2) * fx) * h1;
          C[c + 2] = (((a1 - a0) * gy + (a3 - a2) * fy) * gx + ((b1 - b0) * gy + (b3 - b2) * fy) * fx) * h1;
        } else {
          let q = 0, m = 0;
          for (let e = 0; e < 8; e++) {
            const f = k + (e >> 2) * sx + (e >> 1 & 1) * sy + (e & 1);
            if (!va[f]) continue;
            const r = (e >> 2 ? fx : gx) * (e >> 1 & 1 ? fy : gy) * (e & 1 ? fz : gz);
            q += r * ua[f]; m += r;
          }
          if (m > 1e-3) v[p * 3 + a] = q / m;
          C[c] = C[c + 1] = C[c + 2] = 0;
        }
      }
      const m = v[p * 3] ** 2 + v[p * 3 + 1] ** 2 + v[p * 3 + 2] ** 2;
      if (m > tope * tope) for (let a = 0; a < 3; a++) v[p * 3 + a] *= tope / sqrt(m);
      for (let e = p * 9; e < p * 9 + 9; e++) C[e] = max(-gira, min(gira, C[e]));
    }
  }

  // ----------------------------------------------------------- second half
  // Once the bodies are where they go, the liquid goes along its own speed.
  mueve(dt) {
    const { np, x, v, u, vale, lo, h, s: [sx, sy], libre, marca, n, tope } = this, h1 = 1 / h, o = this._o, m = [0, 0, 0], y = [0, 0, 0];
    this.cuerpos.forEach((c) => { c.R0 = Float64Array.from(c.R); c.p0 = c.p; c.pone(); });
    const borde = 0.12 * h, hi = n.map((q, a) => lo[a] + (q - 2.5) * h);
    for (let p = 0; p < np; p++) {
      const i3 = p * 3;
      if (libre[p] === 2) {
        const a = x[i3], b = x[i3 + 1], c = x[i3 + 2];
        this.charco.baja(p, dt);
        this._cruza(i3, a, b, c, borde);
        const d = this._solido(x[i3], x[i3 + 1], x[i3 + 2], 0), q = this.quien;
        if (q >= 0 && d < borde) { this._fuera(q, x[i3], x[i3 + 1], x[i3 + 2], o); for (let a = 0; a < 3; a++) x[i3 + a] += (borde - d) * o[a]; }
        for (let a = 0; a < 2; a++) if (!(x[i3 + a] > lo[a] + 3.5 * h && x[i3 + a] < hi[a] - h)) libre[p] = 1;
        continue;
      }
      if (libre[p]) {
        const xa = x[i3], xb = x[i3 + 1], xc = x[i3 + 2];
        v[i3 + 2] -= this.g * dt;
        for (let a = 0; a < 3; a++) x[i3 + a] += dt * v[i3 + a];
        this._cruza(i3, xa, xb, xc, borde);
        // Off the grid, but not out of the world: it stops where it lands, and goes with it.
        const d = this._solido(x[i3], x[i3 + 1], x[i3 + 2], 0), q = this.quien;
        if (d < borde) {
          this._fuera(q, x[i3], x[i3 + 1], x[i3 + 2], o);
          for (let a = 0; a < 3; a++) x[i3 + a] += (borde - d) * o[a], v[i3 + a] = q < 0 ? 0 : this.cuerpos[q].v[a];
        }
        if (x[i3 + 2] < borde) x[i3 + 2] = borde;
        continue;
      }
      for (let a = 0; a < 3; a++) y[a] = (x[i3 + a] + dt / 2 * v[i3 + a] - lo[a]) * h1, m[a] = v[i3 + a];
      const celda = floor(y[0]) * sx + floor(y[1]) * sy + floor(y[2]), lejos = marca[celda] && this.d[3][celda] > 3 * h;
      if (marca[celda]) for (let a = 0; a < 3; a++) {
        const qx = y[0] - (a === 0 ? 0 : 0.5), qy = y[1] - (a === 1 ? 0 : 0.5), qz = y[2] - (a === 2 ? 0 : 0.5), i = floor(qx), j = floor(qy), l = floor(qz);
        const fx = qx - i, fy = qy - j, fz = qz - l, k = i * sx + j * sy + l, ua = u[a], va = vale[a];
        let q = 0, w = 0;
        for (let e = 0; e < 8; e++) {
          const f = k + (e >> 2) * sx + (e >> 1 & 1) * sy + (e & 1);
          if (!va[f] || !marca[f]) continue;
          const r = (e >> 2 ? fx : 1 - fx) * (e >> 1 & 1 ? fy : 1 - fy) * (e & 1 ? fz : 1 - fz);
          q += r * ua[f]; w += r;
        }
        if (w > 0.5) m[a] = q / w;
      }
      if (m[0] ** 2 + m[1] ** 2 + m[2] ** 2 > tope * tope) for (let a = 0; a < 3; a++) m[a] = v[i3 + a];
      const xa = x[i3], xb = x[i3 + 1], xc = x[i3 + 2];
      for (let a = 0; a < 3; a++) x[i3 + a] += dt * m[a];
      if (!lejos) this._cruza(i3, xa, xb, xc, borde);
      for (let v2 = lejos ? 2 : 0; v2 < 2; v2++) {      // far from everything there is nothing to look for
        const d = this._solido(x[i3], x[i3 + 1], x[i3 + 2], 0);
        if (d > 0.6 * h) break;
        const q = this.quien, c = q < 0 ? null : this.cuerpos[q];
        this._fuera(q, x[i3], x[i3 + 1], x[i3 + 2], o);
        let ax = 0, ay = 0, az = 0;
        if (c) {
          const rx = x[i3] - c.com[0], ry = x[i3 + 1] - c.com[1], rz = x[i3 + 2] - c.com[2], w = c.w;
          ax = c.v[0] + w[1] * rz - w[2] * ry; ay = c.v[1] + w[2] * rx - w[0] * rz; az = c.v[2] + w[0] * ry - w[1] * rx;
        }
        const rx = v[i3] - ax, ry = v[i3 + 1] - ay, rz = v[i3 + 2] - az, vn = rx * o[0] + ry * o[1] + rz * o[2], q2 = d < borde ? min(vn, 0) : 0;
        // It does not go in, and what runs along a wall drags: little if it is deep, and a film stops at once.
        const eje = abs(o[2]) > 0.6 ? 2 : abs(o[0]) > abs(o[1]) ? 0 : 1, encima = celda + (o[eje] > 0 ? this.s[eje] : -this.s[eje]);
        const hondo = h * max(0.06, (this.lleno[celda] + (marca[encima] ? this.lleno[encima] : 0)) / G2), pega = 3 * this.l.roce * dt / (hondo * hondo), frena = pega / (1 + pega);
        const lx = rx - vn * o[0], ly = ry - vn * o[1], lz = rz - vn * o[2];
        v[i3] += -q2 * o[0] - frena * lx; v[i3 + 1] += -q2 * o[1] - frena * ly; v[i3 + 2] += -q2 * o[2] - frena * lz;
        if (d >= borde) break;
        for (let a = 0; a < 3; a++) x[i3 + a] += (borde - d) * o[a];
      }
      const m2 = v[i3] ** 2 + v[i3 + 1] ** 2 + v[i3 + 2] ** 2;
      if (m2 > tope * tope) for (let a = 0; a < 3; a++) v[i3 + a] *= tope / sqrt(m2);
      for (let a = 0; a < 3; a++) if (!(x[i3 + a] > lo[a] + 2.5 * h && x[i3 + a] < hi[a])) libre[p] = 1;
    }
  }

  // The wall of a glass is thinner than a step: it is looked for all along the way, as seen from the glass.
  _cruza(i, a, b, e, borde) {
    const x = this.x, o = this._o;
    for (const { f, R, p, R0, p0 } of this.cuerpos) {
      const X = x[i] - p[0], Y = x[i + 1] - p[1], Z = x[i + 2] - p[2], l = f.lejos + 0.01;
      if (X * X + Y * Y + Z * Z > l * l) continue;
      a -= p0[0]; b -= p0[1]; e -= p0[2];
      let u = R0[0] * a + R0[3] * b + R0[6] * e, v = R0[1] * a + R0[4] * b + R0[7] * e, w = R0[2] * a + R0[5] * b + R0[8] * e;
      let s = R[0] * X + R[3] * Y + R[6] * Z, t = R[1] * X + R[4] * Y + R[7] * Z, q = R[2] * X + R[5] * Y + R[8] * Z;
      a += p0[0]; b += p0[1]; e += p0[2];
      const L = sqrt((s - u) ** 2 + (t - v) ** 2 + (q - w) ** 2);
      if (L < 1e-4 || f.dist(u, v, w) > L + borde) continue;
      const n = min(40, ceil(L / 4e-4)), k = 1 / n;
      let du = (s - u) * k, dv = (t - v) * k, dw = (q - w) * k, choca = false;
      for (let j = 0; j < n; j++) {
        u += du; v += dv; w += dw;
        const d = f.dist(u, v, w);
        if (d >= borde) continue;
        f.fuera(u, v, w, o);
        choca = true;
        const g = borde - d, m = min(0, du * o[0] + dv * o[1] + dw * o[2]);
        u += g * o[0]; v += g * o[1]; w += g * o[2];
        du -= m * o[0]; dv -= m * o[1]; dw -= m * o[2];
      }
      if (choca) for (let c = 0; c < 3; c++) x[i + c] = p[c] + R[c * 3] * u + R[c * 3 + 1] * v + R[c * 3 + 2] * w;
    }
  }

  _entran() {
    const { np, x, lo, h, n, libre } = this;
    for (let p = 0; p < np; p++) {
      libre[p] = 0;
      for (let a = 0; a < 3; a++) { const q = (x[p * 3 + a] - lo[a]) / h; if (!(q > 3.5 && q < n[a] - 3.5)) libre[p] = 1; }
    }
  }

  // Neighbours together in memory: far faster to move.
  _ordena() {
    const { np, x, v, C, lo, h, n, libre, cuenta, s: [sx, sy] } = this, N = n[0] * sx, k = new Int32Array(np);
    cuenta.fill(0, 0, N + 1);
    for (let p = 0; p < np; p++) {
      k[p] = libre[p] === 1 ? 0 : floor((x[p * 3] - lo[0]) / h) * sx + floor((x[p * 3 + 1] - lo[1]) / h) * sy + floor((x[p * 3 + 2] - lo[2]) / h);
      cuenta[k[p] + 1]++;
    }
    for (let i = 0; i < N; i++) cuenta[i + 1] += cuenta[i];
    const X = new Float32Array(np * 3), V = new Float32Array(np * 3), D = new Float32Array(np * 9), L = new Uint8Array(np);
    for (let p = 0; p < np; p++) {
      const q = cuenta[k[p]]++;
      for (let a = 0; a < 3; a++) X[q * 3 + a] = x[p * 3 + a], V[q * 3 + a] = v[p * 3 + a];
      for (let a = 0; a < 9; a++) D[q * 9 + a] = C[p * 9 + a];
      L[q] = libre[p];
    }
    this.x.set(X); this.v.set(V); this.C.set(D); this.libre.set(L);
  }

  // Two particles in one place would be liquid lost: they make room for each other. They have to be in order.
  _aparta() {
    const { np, x, lo, h, libre, cuenta, s: [sx, sy] } = this, l = 0.45 * h, l2 = l * l, h1 = 1 / h, D = new Float32Array(np * 3), tope = 0.2 * h;
    for (let v = 0; v < 2; v++) {
      if (v) D.fill(0);
      for (let p = 0; p < np; p++) {
        if (libre[p]) continue;
        const a = x[p * 3], b = x[p * 3 + 1], c = x[p * 3 + 2], i = (a - lo[0]) * h1, j = (b - lo[1]) * h1, k = (c - lo[2]) * h1;
        for (let I = floor(i - 0.65); I <= i + 0.65; I++) for (let J = floor(j - 0.65); J <= j + 0.65; J++) {
          const t = I * sx + J * sy, fin = cuenta[t + floor(k + 0.65)];
          for (let q = max(p + 1, cuenta[t + floor(k - 0.65) - 1]); q < fin; q++) {
            if (libre[q]) continue;
            let e = x[q * 3] - a, f = x[q * 3 + 1] - b, g = x[q * 3 + 2] - c, m = e * e + f * f + g * g;
            if (m >= l2) continue;
            if (m < 1e-14) e = ((p * 7919) % 13 - 6) * 1e-6, f = ((q * 104729) % 11 - 5) * 1e-6, g = ((p + q) % 7 - 3) * 1e-6, m = e * e + f * f + g * g || 1;
            m = sqrt(m);
            const w = 0.25 * (l - m) / m;
            D[p * 3] -= w * e; D[p * 3 + 1] -= w * f; D[p * 3 + 2] -= w * g; D[q * 3] += w * e; D[q * 3 + 1] += w * f; D[q * 3 + 2] += w * g;
          }
        }
      }
      for (let p = 0; p < np; p++) {
        let a = D[p * 3], b = D[p * 3 + 1], c = D[p * 3 + 2];
        const m = sqrt(a * a + b * b + c * c);
        if (m === 0) continue;
        if (m > tope) a *= tope / m, b *= tope / m, c *= tope / m;
        a += x[p * 3]; b += x[p * 3 + 1]; c += x[p * 3 + 2];
        if (this._solido(a, b, c, 0) > 0.1 * h) x[p * 3] = a, x[p * 3 + 1] = b, x[p * 3 + 2] = c;
      }
    }
  }
}
