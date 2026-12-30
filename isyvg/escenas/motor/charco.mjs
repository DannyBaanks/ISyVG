// Liquid lying on the table, thinner than the cells of the grid: a puddle.
//
// Water on a table settles some 3 mm deep, one cell, too little for a pressure
// solved in cells. There the liquid is seen from above: how deep it is at each
// spot, and what its weight, its surface and the wood do to it (shallow water,
// with the edge of a drop on a solid: it moves forward at one angle, back at
// a much lower one, and in between it stays where it is).

const { min, max, floor, sqrt, abs } = Math;
const AVANZA = 0.5, VUELVE = 0.06;   // 1 - cos of the angle its edge needs to go on (60°) and to come back (20°)
const PIEL = 0.0010;                 // m: thinner than this, the table is felt through it
const VETA = 0.05;                   // how much the wood holds back what runs over it
export const BAJO = 2, HONDO = 1.45; // in cells: what counts as lying on the table, and how deep it is before it is seen in cells

export class Charco {
  constructor(agua) { this.a = agua; this.act = []; this.N = 0; }

  _reserva(N) {
    this.N = N;
    for (const k of ["H", "T", "Z", "P", "K", "U", "V", "wu", "wv"]) this[k] = new Float32Array(N);
    this.es = new Uint8Array(N);                    // 1 seen here, 2 a film, 3 something stands on it
    this.de = new Int8Array(N);
    this.act = []; this.puesto = new Int32Array(N); this.que = new Int8Array(N);
  }

  // Which particles are a film, before the grid is filled with the others.
  separa() {
    const { x, np, libre, lo, h, n } = this.a, [nx, ny] = n, h1 = 1 / h, techo = BAJO * h, uno = 1 / 8 * h;
    if (nx * ny > this.N) this._reserva(floor(nx * ny * 1.2));
    if (this.nx !== nx || this.ny !== ny || this.x0 !== lo[0] || this.y0 !== lo[1]) {
      this.es.fill(0); this.H.fill(0); this.Z.fill(0); this.U.fill(0); this.V.fill(0); this.wu.fill(0); this.wv.fill(0);
      this.act.length = 0;
      this.nx = nx; this.ny = ny; this.x0 = lo[0]; this.y0 = lo[1];
    }
    const { H, T, Z, es, act, U, V, wu, wv, de } = this;
    for (const k of act) es[k] = H[k] = Z[k] = U[k] = V[k] = wu[k] = wv[k] = 0;
    act.length = 0;
    for (let p = 0; p < np; p++) {
      if (libre[p] === 1) continue;
      libre[p] = 0;
      const z = x[p * 3 + 2];
      if (z > techo) continue;
      const X = (x[p * 3] - lo[0]) * h1 - 0.5, Y = (x[p * 3 + 1] - lo[1]) * h1 - 0.5, i = floor(X), j = floor(Y), fx = X - i, fy = Y - j, k = i * ny + j;
      const a = (1 - fx) * (1 - fy) * uno, b = (1 - fx) * fy * uno, c = fx * (1 - fy) * uno, d = fx * fy * uno;
      H[k] += a; H[k + 1] += b; H[k + ny] += c; H[k + ny + 1] += d;
      Z[k] += a * z; Z[k + 1] += b * z; Z[k + ny] += c * z; Z[k + ny + 1] += d * z;
      if (es[k] !== 4) {
        es[k] = 4;                                  // its surroundings are written down once
        for (let q = -2; q < 4; q++) for (let r = -2; r < 4; r++) { const t = k + q * ny + r; if (!es[t]) es[t] = 1, act.push(t); }
        if (!this._en) this._en = new Set();
        this._en.add(k);
      }
    }
    if (this._en) { for (const k of this._en) es[k] = 1, act.push(k); this._en.clear(); }
    // A cell can be written down twice.
    let m = 0;
    for (const k of act) if (es[k] === 1) es[k] = 5, act[m++] = k;
    act.length = m;
    for (const k of act) {
      es[k] = 1;
      const i = floor(k / ny), X = lo[0] + (i + 0.5) * h, Y = lo[1] + (k - i * ny + 0.5) * h;
      this.a._solido(X, Y, h / 2, 0);
      de[k] = this.a.quien;
      if (de[k] < 0 && this.a._solido(X, Y, 1.5 * h, 0) < 0.4 * h) de[k] = this.a.quien;
      if (de[k] >= 0) es[k] = 3;
      if (H[k] > 0) Z[k] /= H[k];
    }
    // The grain of the particles, out.
    for (const s of [ny, 1]) {
      for (const k of act) {
        let q = H[k];
        if (es[k] !== 3) { if (es[k + s] === 1) q += 0.25 * (H[k + s] - H[k]); if (es[k - s] === 1) q += 0.25 * (H[k - s] - H[k]); }
        T[k] = q;
      }
      for (const k of act) H[k] = T[k];
    }
    for (const k of act) if (es[k] === 1 && H[k] < HONDO * h) es[k] = 2;
    let hay = 0;
    for (let p = 0; p < np; p++) if (!libre[p] && x[p * 3 + 2] <= techo && es[this._col(p)] === 2) libre[p] = 2, hay++;
    this.hay = hay;
  }

  _col(p) { const { x, lo, h } = this.a; return floor((x[p * 3] - lo[0]) / h) * this.ny + floor((x[p * 3 + 1] - lo[1]) / h); }

  empuja(dt) {
    if (!this.hay) return;
    const { x, v, C, np, libre, lo, h, l, g, cuerpos } = this.a, { ny, H, T, P, K, es, act, U, V, wu, wv, de } = this, h1 = 1 / h;
    for (let p = 0; p < np; p++) {
      if (libre[p] !== 2) continue;
      const X = (x[p * 3] - lo[0]) * h1, Y = (x[p * 3 + 1] - lo[1]) * h1, i0 = floor(X), j0 = floor(Y), i1 = floor(X - 0.5), j1 = floor(Y - 0.5), c = p * 9;
      for (let e = 0; e < 4; e++) {
        const a = e >> 1, b = e & 1;
        let ex = i0 + a - X, ey = j1 + b + 0.5 - Y, r = (1 - abs(ex)) * (1 - abs(ey)), k = (i0 + a) * ny + j1 + b;
        U[k] += r * (v[p * 3] + (C[c] * ex + C[c + 1] * ey) * h); wu[k] += r;
        ex = i1 + a + 0.5 - X; ey = j0 + b - Y; r = (1 - abs(ex)) * (1 - abs(ey)); k = (i1 + a) * ny + j0 + b;
        V[k] += r * (v[p * 3 + 1] + (C[c + 3] * ex + C[c + 4] * ey) * h); wv[k] += r;
      }
    }
    // What pushes: its weight, how its surface bends, and the table under what is very thin.
    const st = l.tension / l.densidad, seco = 2 / PIEL, sg = st / (h * h);
    for (const k of act) {
      if (es[k] === 3) continue;
      let q = 0;
      for (const s of [-ny, ny, -1, 1]) if (es[k + s] === 1 || es[k + s] === 2) q += min(H[k + s], HONDO * h) - min(H[k], HONDO * h);
      K[k] = H[k] < PIEL ? seco * (1 - H[k] / PIEL) : 0;
      P[k] = g * H[k] - sg * q + st * VUELVE * K[k];
    }
    const cara = (W, w, s) => {
      for (const k of act) {
        const q = k - s, a = es[q], b = es[k];
        let u = 0, val = 0;
        if ((a === 2 || b === 2) && a && b) {
          if (a === 3 || b === 3) {
            const c = cuerpos[de[a === 3 ? q : k]];
            u = c.v[s === 1 ? 1 : 0]; val = 2;
            // It may go away from what stands there.
            if (w[k] > 1e-4) u = a === 3 ? max(u, W[k] / w[k]) : min(u, W[k] / w[k]);
          } else if (w[k] > 1e-4) {
            u = W[k] / w[k] - dt * (P[k] - P[q]) * h1;
            const dk = K[k] - K[q], f = dt * st * (AVANZA - VUELVE) * abs(dk) * h1;
            if (u * dk > 0) u = u > 0 ? max(0, u - f) : min(0, u + f);
            const e = max(2e-4, (H[k] + H[q]) / 2);
            u /= 1 + dt * (3 * l.roce / (e * e) + VETA * abs(u) / e);
            val = 1;
          }
        }
        T[k] = u; w[k] = val;
      }
      for (const k of act) W[k] = T[k];
    };
    cara(U, wu, ny); cara(V, wv, 1);
    // How each spot gets thicker or thinner.
    for (const k of act) P[k] = es[k] === 2 && wu[k] && wu[k + ny] && wv[k] && wv[k + 1] ? (U[k + ny] - U[k] + V[k + 1] - V[k]) * h1 : 0;
    const o = [0, 0, 0], da = (W, w, X, Y) => {
      const i = floor(X), j = floor(Y), fx = X - i, fy = Y - j, k = i * ny + j;
      const a = w[k] ? 1 : 0, b = w[k + 1] ? 1 : 0, c = w[k + ny] ? 1 : 0, d = w[k + ny + 1] ? 1 : 0;
      const m = (1 - fx) * ((1 - fy) * a + fy * b) + fx * ((1 - fy) * c + fy * d);
      if (m < 1e-3) return false;
      o[0] = ((1 - fx) * ((1 - fy) * a * W[k] + fy * b * W[k + 1]) + fx * ((1 - fy) * c * W[k + ny] + fy * d * W[k + ny + 1])) / m;
      if (a + b + c + d === 4) {
        o[1] = ((1 - fy) * (W[k + ny] - W[k]) + fy * (W[k + ny + 1] - W[k + 1])) * h1;
        o[2] = ((1 - fx) * (W[k + 1] - W[k]) + fx * (W[k + ny + 1] - W[k + ny])) * h1;
      } else o[1] = o[2] = 0;
      return true;
    };
    for (let p = 0; p < np; p++) {
      if (libre[p] !== 2) continue;
      const X = (x[p * 3] - lo[0]) * h1, Y = (x[p * 3 + 1] - lo[1]) * h1, c = p * 9;
      for (let e = 0; e < 9; e++) C[c + e] = 0;
      if (da(U, wu, X, Y - 0.5)) v[p * 3] = o[0], C[c] = o[1], C[c + 1] = o[2];
      if (da(V, wv, X - 0.5, Y)) v[p * 3 + 1] = o[0], C[c + 3] = o[1], C[c + 4] = o[2];
    }
  }

  // It lies as deep as there is liquid, and what is above that still falls.
  baja(p, dt) {
    const { x, v, h, g } = this.a, k = this._col(p), i = p * 3, H = max(this.H[k], 0.25 * h), Z = this.Z[k], z = x[i + 2];
    x[i] += dt * v[i]; x[i + 1] += dt * v[i + 1];
    if (z > H || v[i + 2] < -0.05) {
      v[i + 2] -= g * dt;
      x[i + 2] += dt * v[i + 2];
      if (x[i + 2] < H) v[i + 2] = 0;
    } else {
      const r = Z > 0 ? min(1, dt / 0.02) * max(-0.5, min(1, H / 2 / Z - 1)) : 0;
      v[i + 2] = 0;
      x[i + 2] = z * (1 + r - dt * max(-60, min(60, this.P[k])));
    }
    if (!(x[i + 2] > 0.06 * h)) x[i + 2] = 0.06 * h, v[i + 2] = 0;
  }
}
