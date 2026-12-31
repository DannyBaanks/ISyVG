"""El cuarto de noche: muro, ventana abierta, cortina y afuera una ciudad con distancia de verdad. Blender (Cycles)."""
import argparse, sys, time
from pathlib import Path
import numpy as np
a = argparse.ArgumentParser(); a.add_argument("sim"); a.add_argument("sale"); a.add_argument("--cuales", default=""); a.add_argument("--ancho", type=int, default=640)
a.add_argument("--muestras", type=int, default=48); a.add_argument("--expo", type=float, default=2.1); a.add_argument("--hilos", type=int, default=4); a.add_argument("--tarjeta", default=""); a.add_argument("--toma", default="cuarto"); a.add_argument("--gato", type=int, default=1); a.add_argument("--hebras", type=int, default=300000)
o = a.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None)
import bpy
from mathutils import Matrix, Vector
aqui = Path(__file__).resolve().parent
# Las recetas de material de ISyVG, sin su escenario de mesa.
fuente = (Path(__file__).resolve().parents[3] / "isyvg/escenas/cycles_dentro.py").read_text(encoding="utf-8")
G = {"__name__": "dentro", "bpy": bpy, "np": np, "Matrix": Matrix, "Vector": Vector, "S": bpy.context.scene, "P": {}, "radians": np.radians, "Path": Path}
trozo = lambda a, b: fuente[fuente.index(a):fuente.index(b)]
exec("from math import radians\n" + trozo("def lin(hx)", "def nube(q, d)") + trozo("def objeto(", "def charco(") + trozo("def casquete(", "SUYOS = []"), G)
sys.path.insert(0, str(aqui)); import gato as g_
S, Red, lin, tone = bpy.context.scene, G["Red"], G["lin"], G["tone"]
for x in list(bpy.data.objects): bpy.data.objects.remove(x)
sim, sale = Path(o.sim), Path(o.sale); sale.mkdir(parents=True, exist_ok=True)
MURO, VX, VZ, BARRA = 0.30, (-0.5, 0.5), (0.85, 1.95), (2.08, -0.128)


def malla(nombre, v, f, mat, liso=False):
    me = bpy.data.meshes.new(nombre); me.from_pydata([tuple(map(float, p)) for p in v], [], [tuple(map(int, q)) for q in f])
    me.materials.append(mat)
    if liso: me.shade_smooth()
    ob = bpy.data.objects.new(nombre, me); S.collection.objects.link(ob); return ob


CARAS = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]


def caja(nombre, lo, hi, mat, bisel=0.0):
    ob = malla(nombre, [[(lo, hi)[i >> k & 1][k] for k in range(3)] for i in range(8)], CARAS, mat)
    if bisel:
        b = ob.modifiers.new("b", "BEVEL"); b.width = bisel; b.segments = 3
    return ob


def tubo(nombre, p, q, r, mat, n=24):
    p, q = Vector(p), Vector(q); d = (q - p).normalized(); u = d.orthogonal().normalized(); w = d.cross(u)
    v = [c + (u * np.cos(t) + w * np.sin(t)) * r for c in (p, q) for t in np.arange(n) * 2 * np.pi / n]
    return malla(nombre, v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n))[::-1], tuple(range(n, 2 * n))], mat)


def emite(col, k, nombre="luz"):
    r = Red(nombre); return r.end(r.n("Emission", Color=(*col, 1), Strength=k).outputs[0])


# ------------------------------------------------------------------ cuarto
yeso = G["liso"]((0.50, 0.49, 0.47, 1), 0.9, 0.5)
pintura = G["liso"]((0.62, 0.60, 0.56, 1), 0.45, 0.1)
laton = G["metal"](lin("#8a6a3a"), 0.3)
caja("muro.izq", (-4, 0, -0.1), (VX[0], MURO, 3), yeso); caja("muro.der", (VX[1], 0, -0.1), (4, MURO, 3), yeso)
caja("muro.abajo", (VX[0], 0, -0.1), (VX[1], MURO, VZ[0] - 0.02), yeso); caja("muro.arriba", (VX[0], 0, VZ[1]), (VX[1], MURO, 3), yeso)
caja("piso", (-4, -5, -0.1), (4, 0, 0), G["madera"](lin("#6b4a30"), 0.4, True)); caja("techo", (-4, -5, 2.6), (4, MURO, 2.7), yeso)
caja("fondo", (-4, -5.1, 0), (4, -5, 2.7), yeso); caja("lado", (-4.1, -5, 0), (-4, 0, 2.7), yeso); caja("lado2", (4, -5, 0), (4.1, 0, 2.7), yeso)
caja("alfeizar", (-0.58, -0.09, VZ[0] - 0.03), (0.58, MURO + 0.03, VZ[0]), pintura, 0.004)
m, F = 0.045, MURO - 0.14          # el marco va del lado de la calle
for lo, hi in (((VX[0], 0.051 + F, VZ[0]), (VX[0] + m, 0.114 + F, VZ[1])), ((VX[1] - m, 0.051 + F, VZ[0]), (VX[1], 0.114 + F, VZ[1])), ((VX[0], 0.05 + F, VZ[1] - m), (VX[1], 0.115 + F, VZ[1])), ((VX[0], 0.05 + F, VZ[0]), (VX[1], 0.115 + F, VZ[0] + m * .7))):
    caja("marco", lo, hi, pintura, 0.003)
for lo, hi in (((-0.59, -0.016, VZ[0]), (-0.505, 0, VZ[1] + 0.085)), ((0.505, -0.016, VZ[0]), (0.59, 0, VZ[1] + 0.085)), ((-0.59, -0.016, VZ[1] + 0.005), (0.59, 0, VZ[1] + 0.09))):
    caja("moldura", lo, hi, pintura, 0.004)
vid = Red("vidrio"); vid = vid.end(vid.n("MixShader", i0=0.09, i1=vid.n("BsdfTransparent").outputs[0], i2=vid.n("BsdfGlossy", Roughness=0.02).outputs[0]).outputs[0])


def hoja(lado, grados):
    """Hoja de ventana abierta hacia la calle."""
    w, h, g = 0.455, VZ[1] - VZ[0] - 0.09, 0.034
    obs = []
    for lo, hi in (((0, 0, 0), (g, .036, h)), ((w - g, 0, 0), (w, .036, h)), ((0, 0, 0), (w, .036, g)), ((0, 0, h - g), (w, .036, h)), ((0, .008, h * .5 - .01), (w, .028, h * .5 + .01))):
        obs.append(caja("hoja", lo, hi, pintura, 0.003))
    obs.append(caja("cristal", (g, .016, g), (w - g, .020, h - g), vid))
    M = Matrix.Translation((lado * (0.5 - m), 0.118 + F, VZ[0] + 0.04)) @ Matrix.Rotation(np.radians(grados if lado < 0 else 180 - grados), 4, "Z")
    for ob in obs: ob.matrix_world = M


hoja(-1, 98); hoja(1, 80)
tubo("barra", (-0.80, BARRA[1], BARRA[0] + 0.022), (0.80, BARRA[1], BARRA[0] + 0.022), 0.0095, laton)
for x in (-0.81, 0.81):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.019, location=(x, BARRA[1], BARRA[0] + 0.022)); bpy.context.object.data.materials.append(laton); bpy.context.object.data.shade_smooth()
for x in (-0.74, 0.74):
    tubo("soporte", (x, 0, BARRA[0] + 0.022), (x, BARRA[1], BARRA[0] + 0.022), 0.006, laton)

# un dibujo de ISyVG colgado en la pared
if (aqui / "lamina.png").is_file():
    r = Red("lamina"); im = bpy.data.images.load(str(aqui / "lamina.png"))
    r.end(r.pbr(Base_Color=r.n("TexImage", {"image": im}, Vector=r.n("UVMap").outputs[0]).outputs[0], Roughness=0.6, Coat_Weight=0.3, Coat_Roughness=0.06))
    cx, cz, a_, b_ = -1.12, 1.52, 0.25, 0.32
    ob = malla("lamina", [(cx - a_ / 2, -0.016, cz - b_ / 2), (cx + a_ / 2, -0.016, cz - b_ / 2), (cx + a_ / 2, -0.016, cz + b_ / 2), (cx - a_ / 2, -0.016, cz + b_ / 2)], [(0, 1, 2, 3)], r.mat)
    l = ob.data.uv_layers.new(name="UVMap")
    for q, uv in zip(l.data, ((0, 0), (1, 0), (1, 1), (0, 1))): q.uv = uv
    ma = G["madera"](lin("#5a3a22"), 0.4); g = 0.018
    for lo, hi in (((cx - a_ / 2 - g, -.026, cz - b_ / 2 - g), (cx - a_ / 2, 0, cz + b_ / 2 + g)), ((cx + a_ / 2, -.026, cz - b_ / 2 - g), (cx + a_ / 2 + g, 0, cz + b_ / 2 + g)), ((cx - a_ / 2, -.026, cz - b_ / 2 - g), (cx + a_ / 2, 0, cz - b_ / 2)), ((cx - a_ / 2, -.026, cz + b_ / 2), (cx + a_ / 2, 0, cz + b_ / 2 + g))):
        caja("marquito", lo, hi, ma, 0.002)

# ------------------------------------------------------------------ la noche: cada cosa a su distancia real
R = np.random.default_rng(8)
w = bpy.data.worlds.new("cielo"); S.world = w; w.use_nodes = True; t = w.node_tree; t.nodes.clear()
out = t.nodes.new("ShaderNodeOutputWorld"); bg = t.nodes.new("ShaderNodeBackground"); tc = t.nodes.new("ShaderNodeTexCoord"); sep = t.nodes.new("ShaderNodeSeparateXYZ"); rp = t.nodes.new("ShaderNodeValToRGB")
t.links.new(tc.outputs["Generated"], sep.inputs[0]); t.links.new(sep.outputs[2], rp.inputs[0])
e = rp.color_ramp.elements
while len(e) < 5: e.new(0.5)
for el, (p, c) in zip(e, [(0.0, (0.050, 0.040, 0.045)), (0.04, (0.060, 0.050, 0.062)), (0.13, (0.022, 0.031, 0.066)), (0.35, (0.0085, 0.016, 0.043)), (1.0, (0.003, 0.006, 0.020))]): el.position, el.color = p, (*c, 1)
t.links.new(rp.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 1.0; t.links.new(bg.outputs[0], out.inputs[0])


def puntos(nombre, p, r, mat):
    """Muchas lucecitas: octaedros."""
    o8 = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)])
    f8 = np.array([(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)])
    v = (p[:, None] + o8[None] * np.asarray(r).reshape(-1, 1, 1)).reshape(-1, 3)
    ob = malla(nombre, v, (f8[None] + 6 * np.arange(len(p))[:, None, None]).reshape(-1, 3), mat); ob.visible_diffuse = False; ob.visible_shadow = False
    return ob


D = 900.0
az, al = R.uniform(-0.7, 0.7, 520), np.arcsin(R.uniform(0.09, 0.75, 520))
est = np.stack([np.sin(az) * np.cos(al), np.cos(az) * np.cos(al), np.sin(al)], 1) * D
puntos("estrellas", est, 0.13 + 0.42 * R.random(520) ** 6, emite((0.85, 0.9, 1.0), 3.0))
LUNA = Vector((-0.095, 1.0, 0.115)).normalized()
rl = Red("luna"); man = rl.ramp(rl.noise(0.09, 6, 0.6), [(0.38, 0.42), (0.6, 1.0)])
rl.end(rl.n("Emission", Color=rl.mix(1.0, (1.0, 0.95, 0.84, 1), man, "MULTIPLY"), Strength=5.0).outputs[0])
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=D * 0.0125, location=LUNA * D + Vector((0, 0, 1.4))); lu = bpy.context.object; lu.data.materials.append(rl.mat); lu.data.shade_smooth(); lu.visible_diffuse = lu.visible_shadow = False


def cerro(y, base, alto, col, semilla, x=1.3):
    r = np.random.default_rng(semilla); u = np.linspace(-1, 1, 160); h = sum(np.sin(u * k * 3 + r.uniform(0, 6)) / k for k in (1, 2, 3.3, 5.7, 11, 23)); h = base + alto * (h - h.min()) / np.ptp(h)
    v = [(a * y * x, y, z) for a, b in zip(u, h) for z in (-60, b)]
    # la bruma se junta abajo, y el monte trae sus manchas de arboles
    q = Red("cerro"); z = q.n("SeparateXYZ", i0=q.n("NewGeometry").outputs["Position"]).outputs[2]
    m_ = q.math("MULTIPLY_ADD", q.noise(26.0 / y, 8, 0.72, stretch=(1, 1, 2.2)), 0.75, 0.62)
    b_ = q.ramp(q.math("DIVIDE", q.math("SUBTRACT", z, base - 0.25 * alto), alto * 1.15), [(0.0, 1.0), (0.9, 0.0)])
    c_ = q.mix(b_, q.mix(1.0, (*col, 1), q.n("CombineColor", i0=m_, i1=m_, i2=m_).outputs[0], "MULTIPLY"), (col[0] * 1.9, col[1] * 1.75, col[2] * 1.5, 1))
    q.end(q.n("Emission", Color=c_, Strength=1.0).outputs[0])
    malla("cerro", v, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(159)], q.mat)


cerro(700, 14, 62, (0.021, 0.024, 0.042), 3); cerro(420, -4, 30, (0.0125, 0.0145, 0.026), 9)
# la ciudad, en la ladera: mas chica y mas junta mientras mas lejos
n = 4200; y = 60 * (420 / 60) ** R.random(n); x_ = R.uniform(-0.62, 0.62, n) * y; z_ = -13 + (y - 60) * 0.036 + R.normal(size=n) * 1.2
cal = R.random(n)
for k, (c, f) in enumerate((((1.0, 0.55, 0.20), 9), ((1.0, 0.74, 0.42), 8), ((0.75, 0.87, 1.0), 6))):
    q = (cal * 3).astype(int) == k; puntos("ciudad", np.stack([x_, y, z_], 1)[q], (0.045 + 0.00042 * y[q]) * R.uniform(0.6, 1.35, q.sum()), emite(c, f))
# casas cercanas, tres de ellas con alguien despierto
osc = G["liso"]((0.055, 0.056, 0.062, 1), 0.9)
for k, (x0, y0, a_, b_, h) in enumerate(((-9.5, 15, 6, 7, 1.0), (-3.2, 21, 5.5, 6, -0.4), (3.0, 17, 5, 6, 0.55), (8.7, 24, 7, 6, 1.9), (0.6, 33, 6, 6, 0.2))):
    caja("casa", (x0 - a_ / 2, y0, -12), (x0 + a_ / 2, y0 + b_, h), osc); caja("pretil", (x0 - a_ / 2 - .12, y0 - .12, h), (x0 + a_ / 2 + .12, y0 + b_, h + .22), osc)
    for fila in range(3):
        for c in range(3):
            if R.random() < 0.38:
                xx = x0 + (c - 1) * a_ * 0.29; zz = h - 1.15 - fila * 2.5
                caja("prendida", (xx - .42, y0 - .03, zz - .55), (xx + .42, y0 - .01, zz + .5), emite((1.0, 0.50, 0.17), 0.22 + 0.25 * R.random()))
                caja('cruz', (xx - .03, y0 - .06, zz - .55), (xx + .03, y0 - .031, zz + .5), osc); caja('cruz', (xx - .42, y0 - .06, zz + .08), (xx + .42, y0 - .031, zz + .13), osc)
    if k in (0, 2): tubo("tinaco", (x0 + .8, y0 + 2, h), (x0 + .8, y0 + 2, h + 1.25), 0.55, osc)

# luz de luna: entra por la ventana y cruza la tela
s = bpy.data.lights.new("luna", "SUN"); s.energy, s.angle, s.color = 1.15, np.radians(1.2), (0.62, 0.76, 1.0)
ob = bpy.data.objects.new("luna", s); ob.rotation_mode = "QUATERNION"; ob.rotation_quaternion = (-Vector((-0.30, 1.0, 0.46))).to_track_quat("-Z", "Y"); S.collection.objects.link(ob)


def panel(at, to, a_, b_, k, col):
    d = bpy.data.lights.new("p", "AREA"); d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", a_, b_, k, col
    q = bpy.data.objects.new("p", d); q.matrix_world = Matrix.Translation(at) @ (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_matrix().to_4x4(); q.visible_camera = False; S.collection.objects.link(q)


panel((0, 0.75, 1.75), (0, -1, 1.2), 1.4, 1.2, 1.6, (0.50, 0.66, 1.0))          # lo que da el cielo por el hueco
panel((1.5, -2.0, 1.75), (-0.1, 0, 1.0), 0.5, 0.5, 1.1, (1.0, 0.70, 0.44))       # y otra mas suave, atras de quien mira: le da en la cara al gato
panel((-2.3, -1.5, 1.25), (0.2, 0, 1.2), 0.28, 0.28, 3.4, (1.0, 0.58, 0.28))      # una lampara prendida en el cuarto, fuera de cuadro


# ------------------------------------------------------------------ cortina
def velo():
    r = Red("velo")
    dob = r.n("Attribute", {"attribute_type": "GEOMETRY", "attribute_name": "doble"}).outputs["Fac"]
    uv = r.n("Attribute", {"attribute_type": "GEOMETRY", "attribute_name": "uvt"}).outputs["Vector"]
    hilo = r.noise(1.0, 3, 0.6, vec=uv, stretch=(420, 9, 1)); hilo2 = r.noise(1.0, 3, 0.6, vec=uv, stretch=(9, 420, 1))
    tej = r.math("MULTIPLY_ADD", r.math("ADD", hilo, hilo2), 0.22, 0.78)
    col = r.mix(1.0, (0.80, 0.79, 0.76, 1), r.n("CombineColor", i0=tej, i1=tej, i2=tej).outputs[0], "MULTIPLY")
    dif = r.n("BsdfDiffuse", Color=col).outputs[0]; tra = r.n("BsdfTranslucent", Color=col).outputs[0]
    tela = r.n("MixShader", i0=0.52, i1=dif, i2=tra).outputs[0]
    # Entre hilo e hilo se ve lo de atras; de canto se cierra.
    de = r.n("LayerWeight", Blend=0.35).outputs["Facing"]
    abre = r.math("MULTIPLY", r.math("SUBTRACT", 0.46, r.math("MULTIPLY", de, 0.42)), r.math("SUBTRACT", 1.0, r.math("MULTIPLY", dob, 0.8)))
    return r.end(r.n("MixShader", i0=r.math("MAXIMUM", abre, 0.02), i1=tela, i2=r.n("BsdfTransparent").outputs[0]).outputs[0])


def cubica(n, k):
    m_ = (n - 1) * k + 1; x = np.arange(m_) / k; i = np.clip(np.floor(x).astype(int), 0, n - 2); t_ = x - i; W = np.zeros((m_, n))
    for d, c in enumerate((-.5 * t_ + t_ ** 2 - .5 * t_ ** 3, 1 - 2.5 * t_ ** 2 + 1.5 * t_ ** 3, .5 * t_ + 2 * t_ ** 2 - 1.5 * t_ ** 3, -.5 * t_ ** 2 + .5 * t_ ** 3)):
        np.add.at(W, (np.arange(m_), np.clip(i + d - 1, 0, n - 1)), c)
    return W


VELO, telas = velo(), []


def cortina(X, k=3):
    nu, nv = X.shape[:2]; P_ = np.einsum("ai,ijk,bj->abk", cubica(nu, k), X.astype(float), cubica(nv, k)); mu, mv = P_.shape[:2]
    me = bpy.data.meshes.new("cortina"); me.vertices.add(mu * mv); me.vertices.foreach_set("co", P_.astype(np.float32).ravel())
    i = np.arange(mu * mv).reshape(mu, mv); f = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
    me.loops.add(f.size); me.loops.foreach_set("vertex_index", f.astype(np.int32).ravel()); me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", np.arange(0, f.size, 4, dtype=np.int32))
    me.update(calc_edges=True); me.shade_smooth()
    u, v = np.meshgrid(np.linspace(0, 1, mu), np.linspace(0, 1, mv), indexing="ij")
    d = np.maximum(np.maximum(v > 0.965, v < 0.028), np.maximum(u < 0.014, u > 0.986)).astype(np.float32)
    me.attributes.new("doble", "FLOAT", "POINT").data.foreach_set("value", d.ravel())
    me.attributes.new("uvt", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.stack([u * .95, v * 1.5, u * 0], -1).astype(np.float32).ravel())
    me.materials.append(VELO); ob = bpy.data.objects.new("cortina", me); S.collection.objects.link(ob); return ob


# argollas, donde cada pliegue llega a la barra
Z = lambda n: np.load(sim / f"c_{n:03d}.npz")
todos = sorted(int(p.stem[2:]) for p in sim.glob("c_*.npz")); cuales = [int(x) for x in o.cuales.split(",")] if o.cuales else todos
for q in ("X0", "X1"):
    top = Z(todos[0])[q][:, 0]; y = top[:, 1]
    for i in np.flatnonzero((y[1:-1] > y[:-2]) & (y[1:-1] >= y[2:])) + 1:
        bpy.ops.mesh.primitive_torus_add(major_radius=0.0165, minor_radius=0.0017, major_segments=32, minor_segments=10, location=(top[i, 0], BARRA[1], BARRA[0] + 0.0165), rotation=(0, np.pi / 2, 0.12)); bpy.context.object.data.materials.append(laton); bpy.context.object.data.shade_smooth()

# ------------------------------------------------------------------ gato
TOMAS = {"cuarto": ((0.55, -2.30, 1.27), (-0.01, 0.0, 1.27), 43, 2.8, 2.36), "gato": ((0.62, -1.25, 1.17), (-0.115, 0.03, 1.045), 72, 4.0, 1.45)}
ojo_, mira_, lente, fuga, foco = TOMAS[o.toma]
if o.gato:
    V = g_.vivo(); d = np.load(sim / "gato.npz")
    for k, t in enumerate(V.trozos):          # se leen del disco conforme se usan: completas pesan 0.7 GB
        if not (sim / f"f{k}.npy").exists(): np.save(sim / f"f{k}.npy", d[f"f{k}"])
        t.formas = np.load(sim / f"f{k}.npy", mmap_mode="r")
    V.posturas = [g_.animal_vivo.Postura(*q) for q in zip(d["giros"], d["aire"], d["ojos"], d["cierra"])]
    base = g_.animal.lineal(g_.COLORES)
    V.peinar(float(np.linalg.norm(np.subtract(ojo_, V.base.va))) * 36 / lente / o.ancho, (base, base * (0.27, 0.19, 0.14), 0.35 * base + 0.65 * g_.animal.lineal("#efe4d0")), o.hebras)
    alf = [g_.pelo_vivo.mesa(VZ[0])]


def malla_gato(n):
    """La primera vez lo arma; despues solo lo mueve."""
    global GATO
    pieles, hs, ojos, parpados = V.cuadro(n, alf)
    if n is not None and "GATO" not in globals():
        GATO = {"p": [], "h": [], "o": []}
        for v, (_, f, col, _) in zip(pieles, V.suelos):
            ob = malla("gato", v, f, G["piel"](), True); ca = ob.data.attributes.new("color", "FLOAT_COLOR", "POINT")
            ca.data.foreach_set("color", np.concatenate([col, np.ones((len(col), 1))], 1).astype(np.float32).ravel()); GATO["p"].append(ob)
        pel = G["pelo"](None, 0.3)
        for h in hs: GATO["h"].append(G["hebras"]("pelo", h.puntos, h.radio, h.tono, pel, h.tinte))
        for mm in ojos:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1); e_ = bpy.context.object; e_.data.shade_smooth(); e_.data.materials.append(G["ojo"](lin("#9a9a46"))); GATO["o"].append(e_)
        for mm in parpados: GATO["o"].append(G["casquete"]("parpado", 56, G["liso"]([*V.parpado, 1], 0.6)))
        print("hebras", sum(len(h.puntos) for h in hs), flush=True)
    else:
        for ob, v in zip(GATO["p"], pieles): ob.data.vertices.foreach_set("co", v.astype(np.float32).ravel()); ob.data.update()
        for ob, h in zip(GATO["h"], hs): ob.data.attributes["position"].data.foreach_set("vector", h.puntos.ravel()); ob.data.update_tag()
    for ob, mm in zip(GATO["o"], [*ojos, *parpados]): ob.matrix_world = Matrix(mm.tolist())


S.cycles_curves.shape = "RIBBONS"
# ------------------------------------------------------------------ camara y foto
cam = bpy.data.cameras.new("c"); oc = bpy.data.objects.new("c", cam); ojo, mira = Vector(ojo_), Vector(mira_)
oc.matrix_world = Matrix.Translation(ojo) @ (mira - ojo).to_track_quat("-Z", "Y").to_matrix().to_4x4()
cam.sensor_width, cam.lens, cam.clip_end = 36, lente, 3000; cam.dof.use_dof, cam.dof.focus_distance, cam.dof.aperture_fstop, cam.dof.aperture_blades = True, foco, fuga, 9
S.collection.objects.link(oc); S.camera = oc
r = S.render; r.engine = "CYCLES"; c = S.cycles; c.device = "CPU"; r.threads_mode, r.threads = "FIXED", o.hilos
if o.tarjeta:
    pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = o.tarjeta; pr.get_devices()
    for d in pr.devices: d.use = d.type == o.tarjeta
    c.device = "GPU"
c.seed, c.use_animated_seed, c.samples, c.use_adaptive_sampling, c.adaptive_threshold = 19, False, o.muestras, True, 0.02
c.max_bounces, c.diffuse_bounces, c.transmission_bounces, c.transparent_max_bounces, c.sample_clamp_indirect = 8, 4, 8, 24, 4
c.use_denoising, c.denoiser, c.caustics_reflective, c.caustics_refractive = True, "OPENIMAGEDENOISE", False, False
r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = "PNG", "RGB", "8"
S.view_settings.view_transform, S.view_settings.look, S.view_settings.exposure = "AgX", "AgX - Medium High Contrast", o.expo
r.dither_intensity = 0; r.resolution_x, r.resolution_y, r.resolution_percentage = o.ancho, o.ancho * 5 // 8, 100
r.use_persistent_data = True
for n in cuales:
    png = sale / f"cuadro_{n:03d}.png"
    if png.exists(): continue
    t0 = time.time()
    for ob in telas:
        me = ob.data; bpy.data.objects.remove(ob); bpy.data.meshes.remove(me)
    z = Z(n); telas = [cortina(z["X0"]), cortina(z["X1"])]
    if o.gato: malla_gato(n)
    r.filepath = str(png); bpy.ops.render.render(write_still=True)
    print("CUADRO", n, round(time.time() - t0, 1), flush=True)
