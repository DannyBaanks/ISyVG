// Rigid bodies for ISyVG videos: Rapier, deterministic build, fixed step.
//
// An outside engine with one job, like Bob and Blender. It reads bodies (an
// analytic shape, matter, a pose, a push) as JSON on stdin and writes the pose
// of every body at every frame, who touched whom and the energy on stdout.
// It never learns what a "cup" is. No clock, no random numbers.

import RAPIER from "@dimforge/rapier3d-deterministic-compat";
import { readFileSync } from "node:fs";

const e = JSON.parse(readFileSync(0, "utf8"));
await RAPIER.init();

const world = new RAPIER.World({ x: 0, y: 0, z: -e.gravedad });
world.timestep = e.dt;
world.integrationParameters.numSolverIterations = 8;
const v3 = ([x, y, z]) => ({ x, y, z });
const arr = (o) => ("w" in o ? [o.x, o.y, o.z, o.w] : [o.x, o.y, o.z]);

function shape(f) {
  if (f.tipo === "esfera") return RAPIER.ColliderDesc.ball(f.r);
  if (f.tipo === "caja") return RAPIER.ColliderDesc.cuboid(...f.medio);
  if (f.tipo === "malla") return RAPIER.ColliderDesc.trimesh(new Float32Array(f.puntos.flat()), new Uint32Array(f.caras.flat()));
  if (f.tipo === "envolvente") return RAPIER.ColliderDesc.convexHull(new Float32Array(f.puntos.flat()));
  if (f.tipo === "cilindro")
    // Rapier lays its cylinders along y; here up is z.
    return RAPIER.ColliderDesc.cylinder(f.medio_alto, f.r).setRotation({ x: Math.SQRT1_2, y: 0, z: 0, w: Math.SQRT1_2 });
  throw new Error(`forma desconocida: ${f.tipo}`);
}

const bodies = e.cuerpos.map((c) => {
  const desc = (c.fijo ? RAPIER.RigidBodyDesc.fixed() : RAPIER.RigidBodyDesc.dynamic())
    .setTranslation(...c.p).setRotation({ x: c.q[0], y: c.q[1], z: c.q[2], w: c.q[3] })
    .setLinvel(...(c.v ?? [0, 0, 0])).setCcdEnabled(!c.fijo);
  const body = world.createRigidBody(desc);
  // A coat gives. Its whole outline says how much it weighs, but what is hard is the skin below.
  const col = shape(c.blando?.forma ?? c.forma).setFriction(c.rozamiento).setRestitution(c.restitucion);
  if (!c.fijo) col.setDensity(c.blando ? 0 : c.densidad);
  if (c.blando) world.createCollider(shape(c.forma).setDensity(c.densidad).setSensor(true), body);
  return { ...c, body, col: world.createCollider(col, body) };
});
const free = bodies.filter((b) => !b.fijo);
const pairs = [];
bodies.forEach((a, i) => bodies.slice(i + 1).forEach((b) => (a.fijo && b.fijo) || pairs.push({ a, b, on: false })));

// Pressed hair pushes back with van Wyk's law for a mass of fibres: with x the
// share of the room that is solid, P = k (x^3 - x0^3). It pushes less on the
// way back than on the way in, which is where a coat swallows the blow.
const HOLGURA = 0.002, PIERDE = 0.7, SOLIDO = 0.2;   // m/s, share, x where it no longer gives
function cushion(p) {
  p.push = p.stored = 0;
  p.go = [];
  const [b, o] = p.a.blando ? [p.a, p.b] : [p.b, p.a];
  if (!b.blando) return;
  let { alto: H, solido: t } = b.blando;
  if (o.blando) H += o.blando.alto, t += o.blando.solido;
  if (b.body.isSleeping() && (o.fijo || o.body.isSleeping())) return void (p.push = p.kept ?? 0);
  if (!b.col.contactCollider(o.col, H)) return;
  const q = b.body.rotation(), at = b.body.translation(), c = b.body.worldCom(), co = o.body.worldCom();
  const v = b.body.linvel(), w = b.body.angvel(), vo = o.body.linvel(), wo = o.body.angvel();
  const x0 = (t / H) ** 3, go = p.go, near = reach(o.blando?.forma ?? o.forma) + H, m = o.fijo ? b.body.mass() : Math.min(b.body.mass(), o.body.mass());
  // Rubbing turns around smoothly, over a speed the step can follow under this load.
  const slow = Math.max(HOLGURA, (p.kept ?? 0) / m * e.dt);
  for (const [px, py, pz, nx, ny, nz, dA] of b.blando.puntos) {
    const s = turn(q, { x: px, y: py, z: pz });
    s.x += at.x; s.y += at.y; s.z += at.z;
    if (!o.fijo && Math.hypot(s.x - co.x, s.y - co.y, s.z - co.z) > near) continue;
    const hit = o.col.projectPoint(s, false);
    if (!hit || hit.isInside) continue;
    const d = { x: s.x - hit.point.x, y: s.y - hit.point.y, z: s.z - hit.point.z }, gap = Math.hypot(d.x, d.y, d.z);
    if (gap >= H || gap < 1e-7) continue;
    d.x /= gap; d.y /= gap; d.z /= gap;
    const n = turn(q, { x: nx, y: ny, z: nz }), face = -(n.x * d.x + n.y * d.y + n.z * d.z);
    if (face <= 0) continue;
    const h = Math.max(gap, t / SOLIDO), k = b.blando.dureza * dA * face;
    const press = k * ((t / h) ** 3 - x0);
    const r = { x: s.x - c.x, y: s.y - c.y, z: s.z - c.z }, ro = { x: s.x - co.x, y: s.y - co.y, z: s.z - co.z };
    const u = { x: v.x + w.y * r.z - w.z * r.y - vo.x - wo.y * ro.z + wo.z * ro.y,
      y: v.y + w.z * r.x - w.x * r.z - vo.y - wo.z * ro.x + wo.x * ro.z, z: v.z + w.x * r.y - w.y * r.x - vo.z - wo.x * ro.y + wo.y * ro.x };
    const away = u.x * d.x + u.y * d.y + u.z * d.z;
    const f = press * (1 - PIERDE * Math.tanh(away / slow));
    const side = { x: u.x - away * d.x, y: u.y - away * d.y, z: u.z - away * d.z };
    const grip = (b.rozamiento + o.rozamiento) / 2 * f / Math.hypot(side.x, side.y, side.z, slow);
    go.push([s, { x: f * d.x - grip * side.x, y: f * d.y - grip * side.y, z: f * d.z - grip * side.z }]);
    p.push += press;
    p.stored += k * ((t ** 3 / 2) * (1 / h ** 2 - 1 / H ** 2) - x0 * (H - h)) + press * (h - gap);
  }
  // A coat already lying on something does not keep the solver awake.
  p.wake = Math.max(Math.hypot(v.x - vo.x, v.y - vo.y, v.z - vo.z), 0.1 * Math.hypot(w.x - wo.x, w.y - wo.y, w.z - wo.z)) > 0.01;
  p.b1 = b.body, p.b2 = o.fijo ? null : o.body;
  p.kept = p.push;
}

const reach = (f) => f.r && f.medio_alto ? Math.hypot(f.r, f.medio_alto) : f.r ?? (f.medio ? Math.hypot(...f.medio) : Math.max(...f.puntos.map((p) => Math.hypot(...p))));

function turn(q, v) {
  return undo({ x: -q.x, y: -q.y, z: -q.z, w: q.w }, v);
}

function touching(p) {
  const { a, b } = p;
  if (p.push > 0) return true;
  // A pair exists before it touches (Rapier looks a bit ahead), so what counts
  // is that the solver has a contact to hold.
  let yes = false;
  world.contactPair(a.col, b.col, (m) => {
    yes ||= m.numSolverContacts() > 0;
    // A mesh leaves those of its last triangles out: there, being this close is touching.
    if (a.forma.tipo === "malla" || b.forma.tipo === "malla") for (let i = 0; i < m.numContacts(); i++) yes ||= m.contactDist(i) < 5e-4;
  });
  return yes;
}

function energy() {
  let sum = 0;
  for (const { body } of free) {
    const v = body.linvel(), w = body.angvel(), m = body.mass(), I = body.principalInertia();
    const q = body.rotation(), k = body.principalInertiaLocalFrame();
    // Spin in the axes where the inertia is diagonal: undo the pose, then the local frame.
    const s = undo(k, undo(q, w));
    sum += 0.5 * m * (v.x ** 2 + v.y ** 2 + v.z ** 2) + 0.5 * (I.x * s.x ** 2 + I.y * s.y ** 2 + I.z * s.z ** 2)
      + m * e.gravedad * body.worldCom().z;
  }
  for (const p of pairs) sum += p.stored ?? 0;
  return sum;
}

function undo(q, v) {  // rotate v by the inverse of q
  const x = -q.x, y = -q.y, z = -q.z, w = q.w;
  const tx = 2 * (y * v.z - z * v.y), ty = 2 * (z * v.x - x * v.z), tz = 2 * (x * v.y - y * v.x);
  return { x: v.x + w * tx + y * tz - z * ty, y: v.y + w * ty + z * tx - x * tz, z: v.z + w * tz + x * ty - y * tx };
}

const pose = () => Object.fromEntries(free.map(({ id, body }) => [id, {
  p: arr(body.translation()), q: arr(body.rotation()), v: arr(body.linvel()), w: arr(body.angvel()), dormida: body.isSleeping(),
}]));

const frames = [], touches = [];
world.updateSceneQueries?.();
const soft = bodies.some((b) => b.blando);
const advance = () => {
  if (!soft) return void world.step();
  for (const { body } of free) body.resetForces(false), body.resetTorques(false);
  for (const { go, b1, b2, wake } of pairs)
    for (const [at, f] of go ?? []) {
      b1.addForceAtPoint(f, at, wake);
      b2?.addForceAtPoint({ x: -f.x, y: -f.y, z: -f.z }, at, wake);
    }
  world.step();
  pairs.forEach(cushion);
};
if (soft) world.propagateModifiedBodyPositionsToColliders?.(), pairs.forEach(cushion);
// What already lies on its coat has sunk into it before anybody looks.
if (e.asienta) {
  const wait = free.filter((b) => b.suelta);
  wait.forEach((b) => b.body.setEnabled(false));
  for (let k = 0; k < e.asienta / e.dt; k++) advance();
  wait.forEach((b) => b.body.setEnabled(true));
  for (const b of free) if (!b.suelta) b.body.setLinvel(v3([0, 0, 0]), false), b.body.setAngvel(v3([0, 0, 0]), false);
  for (const p of pairs) p.on = touching(p);
}
let before = null, climb = 0, first = null;
for (let step = 0; step < e.cuadros * e.pasos_por_cuadro; step++) {
  // Frame 0 is the instant of letting go, before any step.
  if (step % e.pasos_por_cuadro === 0) frames.push({ t: step * e.dt, cosas: pose() });
  for (const b of free) {
    // Rolling resistance (Coulomb: mu m g r against the spin), which Rapier
    // does not have. Only while it rests on something: air does not brake it.
    if (!b.rodar || !pairs.some((p) => p.on && (p.a === b || p.b === b))) continue;
    const w = b.body.angvel(), speed = Math.hypot(w.x, w.y, w.z);
    if (speed < 1e-9) continue;
    const I = b.body.principalInertia();
    const most = Math.min(I.x, I.y, I.z) * speed;  // it may stop the spin, never reverse it
    const k = -Math.min(b.rodar * b.body.mass() * e.gravedad * b.radio * e.dt, most) / speed;
    b.body.applyTorqueImpulse({ x: w.x * k, y: w.y * k, z: w.z * k }, false);
  }
  const fall = pairs.filter((p) => !p.on).map((p) => [p, p.a.body.linvel(), p.b.body.linvel()]);
  advance();
  for (const p of pairs) {
    const now = touching(p);
    if (now && !p.on) {
      const [, u, w] = fall.find((f) => f[0] === p);
      touches.push({ t: (step + 1) * e.dt, entre: [p.a.id, p.b.id], rapidez: Math.hypot(u.x - w.x, u.y - w.y, u.z - w.z) });
    }
    p.on = now;
  }
  const now = energy();
  if (!Number.isFinite(now)) throw new Error(`la simulación se rompió en el paso ${step + 1}`);
  if (before !== null) climb = Math.max(climb, now - before);
  first ??= now;
  before = now;
}
const mass = Object.fromEntries(free.map(({ id, body }) => [id, body.mass()]));
process.stdout.write(JSON.stringify({
  motor: `rapier3d-deterministic-compat ${RAPIER.version()}`, cuadros: frames, toques: touches, masas_kg: mass,
  energia: { inicial_j: first, final_j: before, mayor_subida_j: climb },
}));
