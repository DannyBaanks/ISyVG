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
  const col = shape(c.forma).setFriction(c.rozamiento).setRestitution(c.restitucion);
  if (!c.fijo) col.setDensity(c.densidad);
  return { ...c, body, col: world.createCollider(col, body) };
});
const free = bodies.filter((b) => !b.fijo);
const pairs = [];
bodies.forEach((a, i) => bodies.slice(i + 1).forEach((b) => (a.fijo && b.fijo) || pairs.push({ a, b, on: false })));

function touching(a, b) {
  // A pair exists before it touches (Rapier looks a bit ahead), so what counts
  // is that the solver has a contact to hold.
  let yes = false;
  world.contactPair(a.col, b.col, (m) => { yes ||= m.numSolverContacts() > 0; });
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
  world.step();
  for (const p of pairs) {
    const now = touching(p.a, p.b);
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
