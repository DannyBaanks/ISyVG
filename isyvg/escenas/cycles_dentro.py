"""Runs INSIDE Blender: turns a solved scene into a picture with Cycles, CPU only.

Knows nothing about the vocabulary beyond recipe names. Usage:
  blender -b --factory-startup --python cycles_dentro.py -- FOLDER
FOLDER holds plano.json and mallas.npz; foto.png and dentro.json are written.
With "cuadros" in the plan it stays open instead: for every line on stdin it
reads cuadro.npz (where each thing went, and its strands) and writes foto.png.
"""

import json
import sys
from math import radians
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

folder = Path(sys.argv[sys.argv.index("--") + 1])
P = json.loads((folder / "plano.json").read_text(encoding="utf-8"))
M = np.load(folder / "mallas.npz")
S = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)


def lin(hx):
    v = [int(hx[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v] + [1.0]


def tone(c, k):
    return [min(1.0, x * k) for x in c[:3]] + [1.0]


# ------------------------------------------------------------------ shaders
class Red:
    """A node tree written as calls: every node returns its first output."""

    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.t = self.mat.node_tree
        self.t.nodes.clear()
        self.out = self.t.nodes.new("ShaderNodeOutputMaterial")
        self.obj = self.t.nodes.new("ShaderNodeTexCoord").outputs["Object"]

    def n(self, kind, _set=None, **inputs):
        node = self.t.nodes.new("ShaderNode" + kind)
        for k, v in (_set or {}).items():
            setattr(node, k, v)
        for k, v in inputs.items():
            self.put(node.inputs[int(k[1:]) if k[0] == "i" and k[1:].isdigit() else k.replace("_", " ")], v)
        return node

    def put(self, socket, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, socket)
        else:
            socket.default_value = v

    def math(self, op, a, b=0.0, c=0.0):
        return self.n("Math", {"operation": op}, i0=a, i1=b, i2=c).outputs[0]

    def noise(self, scale, detail=3.0, rough=0.5, vec=None, stretch=None, warp=0.0):
        v = vec or self.obj
        if stretch:
            v = self.n("Mapping", i0=v, Scale=stretch).outputs[0]
        return self.n("TexNoise", Vector=v, Scale=scale, Detail=detail, Roughness=rough, Distortion=warp).outputs[0]

    def ramp(self, fac, stops):
        node = self.n("ValToRGB", i0=fac)
        e = node.color_ramp.elements
        while len(e) < len(stops):
            e.new(0.5)
        for el, (pos, col) in zip(e, stops):
            el.position, el.color = pos, col if isinstance(col, (list, tuple)) else (col, col, col, 1)
        return node.outputs[0]

    def mix(self, fac, a, b, how="MIX"):
        node = self.t.nodes.new("ShaderNodeMix")
        node.data_type, node.blend_type = "RGBA", how
        for s, v in zip([s for s in node.inputs if s.enabled], (fac, a, b)):
            self.put(s, v)
        return next(s for s in node.outputs if s.enabled)

    def bump(self, height, dist, strength=1.0):
        return self.n("Bump", Height=height, Distance=dist, Strength=strength).outputs[0]

    def pbr(self, **kw):
        return self.n("BsdfPrincipled", **kw).outputs[0]

    def end(self, shader, volume=None):
        self.t.links.new(shader, self.out.inputs[0])
        if volume:
            self.t.links.new(volume, self.out.inputs[1])
        return self.mat


def esmalte(c, rough):
    r = Red("esmalte")
    col = r.mix(r.ramp(r.noise(22, 4), [(0.35, 0.0), (0.7, 1.0)]), tone(c, 0.94), tone(c, 1.03))
    ro = r.math("MULTIPLY_ADD", r.noise(60, 5, 0.6), rough * 0.9, rough * 0.55)
    return r.end(r.pbr(Base_Color=col, Roughness=ro, Coat_Weight=0.35, Coat_Roughness=0.05, Normal=r.bump(r.noise(38, 2), 0.0012, 0.18)))


def mate(c, rough):
    r = Red("mate")
    grain = r.noise(700, 5, 0.65)
    col = r.mix(r.ramp(r.noise(30, 6, 0.6), [(0.3, 0.0), (0.72, 1.0)]), tone(c, 0.8), tone(c, 1.12))
    return r.end(r.pbr(Base_Color=col, Roughness=rough, Normal=r.bump(grain, 0.0006, 0.35)))


def metal(c, rough):
    r = Red("metal")
    streak = r.noise(1.0, 4, 0.7, stretch=(14, 14, 1400))
    ro = r.math("ADD", r.math("MULTIPLY_ADD", streak, rough * 0.7, rough * 0.55), r.math("MULTIPLY", r.ramp(r.noise(18, 6, 0.65), [(0.5, 0.0), (0.75, 1.0)]), 0.12))
    return r.end(r.pbr(Base_Color=c, Metallic=1.0, Roughness=ro, Normal=r.bump(streak, 0.0002, 0.12)))


def vidrio(c=None, _=0.0):
    r = Red("vidrio")
    glass = r.n("BsdfGlass", Color=(0.975, 0.99, 0.982, 1), Roughness=0.0, IOR=1.5, Normal=r.bump(r.noise(16, 1), 0.0008, 0.10)).outputs[0]
    clear = r.n("BsdfTransparent", Color=(0.86, 0.89, 0.875, 1)).outputs[0]
    return r.end(r.n("MixShader", i0=r.n("LightPath").outputs["Is Shadow Ray"], i1=glass, i2=clear).outputs[0])


def madera(c, rough, tabla=False):
    r = Red("madera")
    v, shade = r.obj, None
    if tabla:
        # Planks along x, each cut from another part of the tree.
        x, y, z = r.n("SeparateXYZ", i0=v).outputs
        lane = r.math("DIVIDE", y, 0.135)
        k = r.math("FLOOR", lane)
        rnd = r.n("TexWhiteNoise", {"noise_dimensions": "1D"}, W=k).outputs[0]
        v = r.n("CombineXYZ", i0=r.math("MULTIPLY_ADD", rnd, 7.0, x), i1=r.math("MULTIPLY_ADD", rnd, 3.1, y), i2=rnd).outputs[0]
        edge = r.math("ABSOLUTE", r.math("SUBTRACT", r.math("FRACT", lane), 0.5))
        gap = r.ramp(edge, [(0.488, 1.0), (0.497, 0.0)])
        shade = r.math("MULTIPLY_ADD", rnd, 0.34, 0.8)
    grain = (1.6, 21, 21) if tabla else (26, 26, 2.4)
    warp = r.noise(1.0, 3, 0.5, vec=v, stretch=tuple(g * 0.42 for g in grain))
    ring = r.math("SINE", r.math("MULTIPLY", warp, 46.0))
    rings = r.math("MULTIPLY_ADD", ring, 0.5, 0.5)
    fine = r.noise(1.0, 6, 0.72, vec=v, stretch=tuple(g * s for g, s in zip(grain, (6, 24, 24) if tabla else (24, 24, 6))))
    col = r.mix(r.math("MULTIPLY", rings, 0.62), tone(c, 1.16), tone(c, 0.52))
    col = r.mix(r.ramp(fine, [(0.36, 0.55), (0.6, 0.0)]), col, tone(c, 0.34))
    blot = r.noise(2.2 if tabla else 9, 3, 0.55, vec=v)
    col = r.mix(0.5, col, r.ramp(blot, [(0.25, 0.55), (0.75, 1.0)]), "MULTIPLY")
    height = r.math("MULTIPLY", fine, 0.6)
    if tabla:
        col = r.mix(1.0, col, r.n("CombineColor", i0=shade, i1=shade, i2=shade).outputs[0], "MULTIPLY")
        col = r.mix(gap, (0.012, 0.008, 0.005, 1), col)
        height = r.math("ADD", height, r.math("MULTIPLY", gap, 3.0))
    ro = r.math("ADD", r.math("MULTIPLY", fine, 0.28), rough - 0.12)
    return r.end(r.pbr(Base_Color=col, Roughness=ro, Coat_Weight=0.12, Coat_Roughness=0.3, Normal=r.bump(height, 0.0007, 0.55)))


def marmol(c, rough):
    r = Red("marmol")
    big = r.noise(3.2, 9, 0.62, warp=1.4)
    vein = r.ramp(r.math("ABSOLUTE", r.math("SUBTRACT", big, 0.5)), [(0.0, 1.0), (0.035, 0.0)])
    thin = r.ramp(r.math("ABSOLUTE", r.math("SUBTRACT", r.noise(9, 8, 0.6, warp=1.0), 0.5)), [(0.0, 0.6), (0.018, 0.0)])
    where = r.ramp(r.noise(2.1, 3), [(0.42, 0.0), (0.66, 1.0)])
    base = r.mix(r.ramp(r.noise(2.6, 7, 0.6), [(0.3, 0.0), (0.7, 1.0)]), tone(c, 0.86), tone(c, 1.0))
    v = r.math("MULTIPLY", r.math("MAXIMUM", vein, thin), where)
    col = r.mix(r.math("MULTIPLY", v, 0.72), base, (0.15, 0.155, 0.165, 1))
    return r.end(r.pbr(Base_Color=col, Roughness=r.math("MULTIPLY_ADD", r.noise(40, 4), 0.1, rough - 0.04), Subsurface_Weight=0.06, Subsurface_Radius=(0.004, 0.004, 0.004), Subsurface_Scale=1.0))


def tela(c, rough):
    r = Red("tela")
    x, y, z = r.n("SeparateXYZ", i0=r.obj).outputs
    k = 5200.0
    a = r.math("SINE", r.math("MULTIPLY", r.math("ADD", x, z), k))
    b = r.math("SINE", r.math("MULTIPLY", r.math("ADD", y, z), k))
    weave = r.math("MULTIPLY_ADD", r.math("MULTIPLY", a, b), 0.5, 0.5)
    col = r.mix(r.math("MULTIPLY", weave, 0.5), tone(c, 1.12), tone(c, 0.62))
    col = r.mix(r.ramp(r.noise(45, 6, 0.7), [(0.35, 0.35), (0.7, 0.0)]), col, tone(c, 0.7))
    return r.end(r.pbr(Base_Color=col, Roughness=rough, Sheen_Weight=0.22, Sheen_Roughness=0.4, Normal=r.bump(weave, 0.0003, 0.6)))


def cera(c, rough):
    r = Red("cera")
    return r.end(r.pbr(Base_Color=c, Roughness=rough, Subsurface_Weight=0.75, Subsurface_Radius=(0.022, 0.011, 0.005), Subsurface_Scale=1.0, Normal=r.bump(r.noise(55, 3), 0.0010, 0.25)))


def naranja(c, rough):
    r = Red("naranja")
    pore = r.n("TexVoronoi", Vector=r.obj, Scale=620.0).outputs[0]
    dip = r.ramp(pore, [(0.0, 0.0), (0.55, 1.0)])
    col = r.mix(r.noise(26, 4), (0.78, 0.20, 0.012, 1), (0.84, 0.30, 0.022, 1))
    height = r.math("ADD", dip, r.math("MULTIPLY", r.noise(70, 3), 1.5))
    return r.end(r.pbr(Base_Color=col, Roughness=0.36, Subsurface_Weight=0.18, Subsurface_Radius=(0.006, 0.002, 0.0006), Subsurface_Scale=1.0, Specular_IOR_Level=0.42, Normal=r.bump(height, 0.00045, 0.55)))


def hojas(*_):
    r = Red("hojas")
    lines = r.noise(1.0, 4, 0.8, stretch=(6, 6, 3300))
    col = r.mix(lines, (0.80, 0.72, 0.57, 1), (0.42, 0.34, 0.23, 1))
    return r.end(r.pbr(Base_Color=col, Roughness=0.92, Normal=r.bump(lines, 0.0004, 0.7)))


def lamina(*_):
    r = Red("lamina")
    img = bpy.data.images.load(str(folder / _[0])) if _ and _[0] else None
    if img is None:
        return r.end(r.pbr(Base_Color=(0.62, 0.58, 0.5, 1), Roughness=0.8))
    uv = r.n("UVMap").outputs[0]
    return r.end(r.pbr(Base_Color=r.n("TexImage", {"image": img, "extension": "EXTEND"}, Vector=uv).outputs[0], Roughness=0.55, Coat_Weight=0.25, Coat_Roughness=0.08))


def liquido(which, junto=True):
    """junto: lying together, not a drop on its own."""
    r = Red(which)
    if which == "agua":
        # What is wet looks darker: under a film the light goes back and forth before it comes out.
        z = r.n("SeparateXYZ", i0=r.n("NewGeometry").outputs["Position"]).outputs[2]
        moja = r.ramp(r.math("MULTIPLY", z, 100.0), [(0.30, (0.74, 0.73, 0.72, 1)), (0.55, (1, 1, 1, 1))])
        return r.end(r.n("MixShader", i0=r.n("LightPath").outputs["Is Shadow Ray"], i1=r.n("BsdfGlass", Color=moja if junto else (1, 1, 1, 1), Roughness=0.0, IOR=1.33).outputs[0],
                         i2=r.n("BsdfTransparent", Color=(0.93, 0.96, 0.97, 1)).outputs[0]).outputs[0])
    if which == "te":
        return r.end(r.n("MixShader", i0=r.n("LightPath").outputs["Is Shadow Ray"], i1=r.n("BsdfGlass", Color=(0.80, 0.36, 0.09, 1), Roughness=0.0, IOR=1.33).outputs[0],
                         i2=r.n("BsdfTransparent", Color=(0.78, 0.42, 0.14, 1)).outputs[0]).outputs[0])
    if which == "leche":
        return r.end(r.pbr(Base_Color=(0.84, 0.80, 0.71, 1), Roughness=0.12, Subsurface_Weight=0.5, Subsurface_Radius=(0.006, 0.005, 0.004), Subsurface_Scale=1.0))
    x = r.noise(150, 4, 0.6)
    return r.end(r.pbr(Base_Color=r.mix(r.ramp(x, [(0.5, 0.0), (0.75, 1.0)]), (0.011, 0.0042, 0.0018, 1), (0.05, 0.019, 0.007, 1)), Roughness=0.045, IOR=1.33))


def flama(*_):
    r = Red("flama")
    z = r.n("SeparateXYZ", i0=r.n("TexCoord").outputs["Generated"]).outputs[2]
    col = r.ramp(z, [(0.0, (0.10, 0.16, 0.6, 1)), (0.22, (1, 0.42, 0.10, 1)), (0.6, (1, 0.72, 0.32, 1)), (1.0, (1, 0.5, 0.14, 1))])
    strong = r.n("Emission", Color=(1, 0.62, 0.32, 1), Strength=P["flama"]).outputs[0]
    see = r.n("Emission", Color=col, Strength=P["flama"] * 0.12).outputs[0]
    return r.end(r.n("MixShader", i0=r.n("LightPath").outputs["Is Camera Ray"], i1=strong, i2=see).outputs[0])


def liso(c, rough=0.8, bump=0.0):
    r = Red("liso")
    col = r.mix(r.noise(1.6, 4), tone(c, 0.93), tone(c, 1.04))
    kw = {"Normal": r.bump(r.noise(90, 5, 0.6), 0.0015, bump)} if bump else {}
    return r.end(r.pbr(Base_Color=col, Roughness=rough, **kw))


def paler(c):
    return c ** (1 + c @ np.array([0.2126, 0.7152, 0.0722]))[..., None] if c.ndim > 1 else c ** (1 + c @ np.array([0.2126, 0.7152, 0.0722]))


def piel(*_):
    """Skin painted by vertex: the coat's own colour below it, bare nose, ears and eyelids."""
    r = Red("piel")
    col = r.n("Attribute", {"attribute_type": "GEOMETRY", "attribute_name": "color"}).outputs["Color"]
    return r.end(r.pbr(Base_Color=col, Roughness=0.42, Subsurface_Weight=0.12, Subsurface_Radius=(0.002, 0.0008, 0.0005), Subsurface_Scale=1.0,
                       Specular_IOR_Level=0.4, Normal=r.bump(r.noise(2600, 3), 0.0002, 0.35)))


def ojo(iris):
    """A cat's eye, looking along its own z: slit, fibres, dark ring, wet surface."""
    r = Red("ojo")
    x, y, z = r.n("SeparateXYZ", i0=r.obj).outputs
    rad = r.math("SQRT", r.math("ADD", r.math("MULTIPLY", x, x), r.math("MULTIPLY", y, y)))   # 0 centre, 1 rim of the ball
    ang = r.math("ARCTAN2", y, x)
    fib = r.noise(1.0, 4, 0.6, vec=r.n("CombineXYZ", i0=r.math("MULTIPLY", ang, 7.0), i1=r.math("MULTIPLY", rad, 1.5), i2=0.0).outputs[0])
    deep, pale = tone(iris, 0.55), tone(iris, 1.25)
    col = r.mix(r.ramp(rad, [(0.12, 0.0), (0.6, 1.0)]), (iris[0] * 1.5, iris[1] * 0.95, iris[2] * 0.5, 1), pale)
    col = r.mix(r.ramp(fib, [(0.35, 0.75), (0.62, 0.0)]), col, deep)
    col = r.mix(r.ramp(rad, [(0.74, 0.0), (0.88, 1.0)]), col, (0.012, 0.008, 0.006, 1))
    slit = r.math("ADD", r.math("POWER", r.math("ABSOLUTE", r.math("DIVIDE", x, 0.24)), 1.7), r.math("POWER", r.math("ABSOLUTE", r.math("DIVIDE", y, 0.58)), 1.9))
    col = r.mix(r.ramp(slit, [(0.9, 1.0), (1.0, 0.0)]), col, (0.002, 0.002, 0.002, 1))
    return r.end(r.pbr(Base_Color=col, Roughness=0.35, Coat_Weight=1.0, Coat_Roughness=0.012, Coat_IOR=1.45))


def pelo(c, rough):
    """One strand: darker at the root, lighter at the tip, each a shade apart."""
    r = Red("pelo")
    # Light goes through many strands and comes out paler, the more so the
    # lighter they are: measured against a clay ball of the same colour.
    if c is None:            # painted strand by strand, already corrected
        own = r.n("Attribute", {"attribute_type": "GEOMETRY", "attribute_name": "tinte"}).outputs["Color"]
        dark, light = (r.mix(1.0, own, (k, k, k, 1), "MULTIPLY") for k in (0.5, 1.12))
    else:
        c = list(paler(np.array(c[:3])))
        dark, light = tone(c, 0.42), tone(c, 1.12)
    s = r.n("HairInfo").outputs["Intercept"]
    who = r.n("Attribute", {"attribute_type": "GEOMETRY", "attribute_name": "tono"}).outputs["Fac"]
    col = r.mix(r.ramp(s, [(0.0, 0.0), (0.8, 1.0)]), dark, light)
    k = r.math("MULTIPLY_ADD", who, 0.95, 0.52)
    col = r.mix(1.0, col, r.n("CombineColor", i0=k, i1=k, i2=k).outputs[0], "MULTIPLY")
    hair = r.n("BsdfHairPrincipled", {"model": "CHIANG", "parametrization": "COLOR"}, Color=col, Roughness=rough, Radial_Roughness=0.42,
               Coat=0.0, IOR=1.55, Offset=radians(2.5), Random_Roughness=0.15)
    return r.end(hair.outputs[0])


def hebras(name, pts, rad, shade, mat, tint=None):
    n, k = pts.shape[:2]
    cu = bpy.data.hair_curves.new(name)
    cu.add_curves([k] * n)
    cu.attributes["position"].data.foreach_set("vector", pts.astype(np.float32).ravel())
    cu.attributes.new("radius", "FLOAT", "POINT").data.foreach_set("value", rad.astype(np.float32).ravel())
    cu.attributes.new("tono", "FLOAT", "CURVE").data.foreach_set("value", shade.astype(np.float32))
    if tint is not None:
        rgba = np.concatenate([paler(np.asarray(tint, float)), np.ones((n, 1))], 1)
        cu.attributes.new("tinte", "FLOAT_COLOR", "CURVE").data.foreach_set("color", rgba.astype(np.float32).ravel())
    cu.materials.append(mat)
    o = bpy.data.objects.new(name, cu)
    S.collection.objects.link(o)
    return o


def nube(q, d):
    """Smoke, steam or fog: shade per metre on a grid, which light goes through."""
    n, v = np.array(d.shape), q["celda"]
    me = bpy.data.meshes.new(q["clave"])
    me.vertices.add(d.size)
    me.attributes.new("sombra", "FLOAT", "POINT").data.foreach_set("value", d.astype(np.float32).ravel())
    # Blender makes the volume: each of its cells looks up its number in the list.
    t = bpy.data.node_groups.new(q["clave"], "GeometryNodeTree")
    t.interface.new_socket("G", in_out="INPUT", socket_type="NodeSocketGeometry")
    t.interface.new_socket("G", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    entra, sale = t.nodes.new("NodeGroupInput"), t.nodes.new("NodeGroupOutput")
    une = t.links.new

    def cuenta(op, a, b=0.0, c=0.0):
        m = t.nodes.new("ShaderNodeMath")
        m.operation = op
        for s, x in zip(m.inputs, (a, b, c)):
            if isinstance(x, bpy.types.NodeSocket):
                une(x, s)
            else:
                s.default_value = x
        return m.outputs[0]
    cubo = t.nodes.new("GeometryNodeVolumeCube")
    lo = np.array(q["lo"])
    cubo.inputs["Min"].default_value, cubo.inputs["Max"].default_value = lo, lo + (n - 1) * v
    for k, x in zip("XYZ", n):
        cubo.inputs[f"Resolution {k}"].default_value = int(x)
    xyz = t.nodes.new("ShaderNodeSeparateXYZ")
    une(t.nodes.new("GeometryNodeInputPosition").outputs[0], xyz.inputs[0])
    i, j, k = (cuenta("ROUND", cuenta("DIVIDE", cuenta("SUBTRACT", xyz.outputs[a], float(lo[a])), v)) for a in range(3))
    # Whole numbers: a float stops counting one by one at sixteen million.
    ent = lambda a, b, c: _entero(t, a, b, c)
    toma = t.nodes.new("GeometryNodeSampleIndex")
    toma.data_type = "FLOAT"
    lee = t.nodes.new("GeometryNodeInputNamedAttribute")
    lee.data_type, lee.inputs[0].default_value = "FLOAT", "sombra"
    une(entra.outputs[0], toma.inputs["Geometry"])
    une(lee.outputs[0], toma.inputs["Value"])
    une(ent(ent(i, int(n[1]), j), int(n[2]), k), toma.inputs["Index"])
    une(toma.outputs[0], cubo.inputs["Density"])
    cubo.inputs["Background"].default_value = 0.0
    pinta = t.nodes.new("GeometryNodeSetMaterial")
    pinta.inputs["Material"].default_value = humo(q)
    une(cubo.outputs[0], pinta.inputs[0])
    une(pinta.outputs[0], sale.inputs[0])
    o = bpy.data.objects.new(q["clave"], me)
    o.modifiers.new("nube", "NODES").node_group = t
    S.collection.objects.link(o)
    return o


def _entero(t, a, b, c):
    m = t.nodes.new("FunctionNodeIntegerMath")
    m.operation = "MULTIPLY_ADD"
    for s, x in zip(m.inputs, (a, b, c)):
        if isinstance(x, bpy.types.NodeSocket):
            t.links.new(x, s)
        else:
            s.default_value = x
    return m.outputs[0]


def humo(q):
    r = Red("humo")
    d = r.n("Attribute", {"attribute_name": "density"}).outputs["Fac"]
    da = r.n("VolumeScatter", Color=(*q["tono"], 1), Density=r.math("MULTIPLY", d, q["blanco"]), Anisotropy=q["adelante"]).outputs[0]
    come = r.n("VolumeAbsorption", Color=(0.0, 0.0, 0.0, 1), Density=r.math("MULTIPLY", d, 1 - q["blanco"])).outputs[0]
    r.t.links.new(r.n("AddShader", i0=da, i1=come).outputs[0], r.out.inputs[1])
    return r.mat


RECETAS = {"esmalte": esmalte, "mate": mate, "metal": metal, "vidrio": vidrio, "madera": madera, "marmol": marmol, "tela": tela, "cera": cera}


# ---------------------------------------------------------------- geometry
def objeto(name, verts, faces, mat, smooth=True, uv=None, at=None):
    at = Vector(at or (0, 0, 0))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(Vector(v) - at) for v in verts], [], [tuple(dict.fromkeys(map(int, f))) for f in faces])
    if uv is not None:
        layer = me.uv_layers.new(name="UVMap")
        for loop in me.loops:
            layer.data[loop.index].uv = uv[loop.vertex_index]
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    o.location = at
    S.collection.objects.link(o)
    if smooth:
        me.shade_smooth()
    return o


def charco(which, v, f, d):
    """A liquid as it is this instant: its surface, and the drops that fly on their own as true balls."""
    me = bpy.data.meshes.new("agua")
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.astype(np.float32).ravel())
    me.loops.add(f.size)
    me.loops.foreach_set("vertex_index", f.astype(np.int32).ravel())
    me.polygons.add(len(f))
    me.polygons.foreach_set("loop_start", np.arange(0, f.size, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.shade_smooth()
    me.materials.append(liquido(which))
    o = bpy.data.objects.new("agua", me)
    S.collection.objects.link(o)
    if len(d):
        g = bpy.data.meshes.new("gotas")
        g.vertices.add(len(d))
        g.vertices.foreach_set("co", d[:, :3].astype(np.float32).ravel())
        g.attributes.new("r", "FLOAT", "POINT").data.foreach_set("value", d[:, 3].astype(np.float32))
        t = bpy.data.node_groups.new("gotas", "GeometryNodeTree")
        for k in ("INPUT", "OUTPUT"):
            t.interface.new_socket("Geometry", in_out=k, socket_type="NodeSocketGeometry")
        a, b, c, e, z = (t.nodes.new(k) for k in ("NodeGroupInput", "GeometryNodeMeshToPoints", "GeometryNodeSetMaterial", "GeometryNodeInputNamedAttribute", "NodeGroupOutput"))
        e.data_type, e.inputs["Name"].default_value = "FLOAT", "r"
        g.materials.append(liquido(which, False))
        c.inputs["Material"].default_value = g.materials[0]
        t.links.new(a.outputs[0], b.inputs["Mesh"])
        t.links.new(e.outputs[0], b.inputs["Radius"])
        t.links.new(b.outputs[0], c.inputs["Geometry"])
        t.links.new(c.outputs[0], z.inputs[0])
        q = bpy.data.objects.new("gotas", g)
        S.collection.objects.link(q)
        q.modifiers.new("gotas", "NODES").node_group = t
    return [x for x in bpy.data.objects if x.name.split(".")[0] in ("agua", "gotas")]


def seca(objetos):
    for o in objetos:
        me = o.data
        for m in o.modifiers:
            bpy.data.node_groups.remove(m.node_group)
        mat = me.materials[0] if me.materials else None
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)
        if mat:
            bpy.data.materials.remove(mat)


def casquete(name, grados, mat):
    """A cap of a ball around its own z."""
    n, k = 14, 40
    a = np.radians(np.linspace(0, grados, n + 1))[1:]
    f = np.arange(k) * 2 * np.pi / k
    v = [(0, 0, 1)] + [(np.sin(t) * np.cos(b), np.sin(t) * np.sin(b), np.cos(t)) for t in a for b in f]
    caras = [(0, 1 + j, 1 + (j + 1) % k) for j in range(k)]
    caras += [(1 + i * k + j, 1 + (i + 1) * k + j, 1 + (i + 1) * k + (j + 1) % k, 1 + i * k + (j + 1) % k) for i in range(n - 1) for j in range(k)]
    return objeto(name, v, caras, mat)


SUYOS = []       # every object of a thing, marked with the number of the thing
for i, c in enumerate(P["cosas"]):
    antes = set(bpy.data.objects)
    for h in c.get("hebras", ()):
        hebras(f"{c['id']}.{h}", M[h + "p"], M[h + "r"], M[h + "t"], pelo(None, 0.3), M[h + "c"])["clave"] = h + "p"
    for k, e in enumerate(c.get("ojos", ())):
        if "parpado" in e:
            o = casquete(f"{c['id']}.parpado", 56, liso([*e["parpado"], 1], 0.6))
        else:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1)
            o = bpy.context.object
            o.data.shade_smooth()
            o.data.materials.append(ojo(lin(e["iris"])))
        o.matrix_world = Matrix(e["marco"])
        o["ojo"] = k
    for q in c["partes"]:
        key, papel = q["clave"], q["papel"]
        if papel == "cuerpo":
            m = c["material"]
            if "pelo" in c:
                h = c["pelo"]
                hebras(f"{c['id']}.pelo", M[h + "p"], M[h + "r"], M[h + "t"], pelo(lin(m["tono"]), m["rugoso"]))["clave"] = h + "p"
                mat = liso(tone(lin(m["tono"]), 0.4), 0.9)
            else:
                mat = RECETAS[m["receta"]](lin(m["tono"]) if m["tono"] else None, m["rugoso"])
        elif papel == "piel":
            mat = piel()
        elif papel in ("agua", "cafe", "te", "leche"):
            mat = liquido(papel)
        elif papel == "lamina":
            mat = lamina(c.get("imagen"))
        elif papel == "mecha":
            mat = liso((0.015, 0.012, 0.01, 1), 0.9)
        elif papel == "rabito":
            mat = liso((0.10, 0.13, 0.03, 1), 0.8)
        else:
            mat = {"naranja": naranja, "hojas": hojas, "flama": flama}[papel](None, 0)
        o = objeto(f"{c['id']}.{papel}", M[key + "v"], M[key + "f"], mat, uv=M[key + "u"] if key + "u" in M else None, at=c["at"])
        o["clave"] = key + "v"
        if papel == "flama":
            o.visible_shadow = False
        if key + "c" in M:
            rgba = np.concatenate([M[key + "c"], np.ones((len(M[key + "c"]), 1))], 1)
            o.data.attributes.new("color", "FLOAT_COLOR", "POINT").data.foreach_set("color", rgba.astype(np.float32).ravel())
    for o in bpy.data.objects:
        if o not in antes:
            o["cosa"] = i
            SUYOS.append(o)


CHARCO = charco(P["agua"], M["aguav"], M["aguaf"], M["aguad"]) if P.get("agua") else []


def bruma(sombra):
    """The same faint fog everywhere: a block of it around the set and the camera."""
    r = Red("bruma")
    r.t.links.new(r.n("VolumeScatter", Color=(0.97, 0.985, 1.0, 1), Density=sombra, Anisotropy=0.5).outputs[0], r.out.inputs[1])
    a, b = np.array((-1.9, -2.6, 0.0005)), np.array((1.9, 1.49, 2.2))
    v = [[(a, b)[i >> k & 1][k] for k in range(3)] for i in range(8)]
    o = objeto("bruma", v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], r.mat, smooth=False)
    o.visible_shadow = True


NUBES = [nube(q, M[q["clave"]]) for q in P.get("nubes", ())]
if P.get("parejo"):
    bruma(P["parejo"])


# -------------------------------------------------------------------- set
def cyc(col):
    n, r, back, w = 24, 0.7, 1.7, 5.0
    prof = [(-3.5, 0), (back - r, 0)] + [(back - r + r * np.sin(a), r - r * np.cos(a)) for a in np.linspace(0, np.pi / 2, n)] + [(back, 4.0)]
    v = [(x, y, z) for y, z in prof for x in (-w, w)]
    objeto("fondo", v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)], liso(col, 0.62))


def mesa(mat, wall, rough=0.85):
    w, d0, d1, e, h = 1.5, -1.1, 0.75, 0.012, 0.05
    v = [(-w, d0, 0), (w, d0, 0), (w, d1 - e, 0), (-w, d1 - e, 0), (w, d1, -e), (-w, d1, -e), (w, d1, -h), (-w, d1, -h)]
    objeto("mesa", v, [(0, 1, 2, 3), (3, 2, 4, 5), (5, 4, 6, 7)], mat, smooth=False)
    # The wall may not put the table in its shade: there is no room behind it.
    w = objeto("pared", [(-6, 1.5, -2), (6, 1.5, -2), (6, 1.5, 4), (-6, 1.5, 4)], [(0, 1, 2, 3)], liso(wall, rough, 0.35), smooth=False)
    w.visible_shadow = False


L = P["lugar"]
if L == "estudio":
    cyc(lin("#e2ddd4"))
elif L == "estudio_oscuro":
    cyc(lin("#2b2d31"))
elif L == "mesa_madera":
    mesa(madera(lin("#8f6440"), 0.42, True), lin("#8c8f86"))
else:
    mesa(marmol(lin("#dcd9d3"), 0.12), lin("#c9beb0"))


def panel(at, to, w, h, power, col=(1, 1, 1), seen=True):
    d = bpy.data.lights.new("luz", "AREA")
    d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", w, h, power, col
    o = bpy.data.objects.new("luz", d)
    o.matrix_world = Matrix.Translation(at) @ (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    o.visible_camera = False
    o.visible_glossy = seen
    S.collection.objects.link(o)
    return o


def cielo(col, k):
    w = S.world or bpy.data.worlds.new("w")
    S.world = w
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (*col, 1), k


side = -1 if P["lado"] == "izquierda" else 1
luz = P["luz"]
mid = Vector((0, 0, 0.06))
if luz == "ventana":
    cielo((0.80, 0.86, 1.0), 0.10)
    # A real window: panes with bars between them, so reflections read as one.
    def ventana(o, eje, power, hojas=(-1, 0, 1)):
        inward = (mid - o).normalized()
        along = (eje - inward * inward.dot(eje)).normalized()
        up = inward.cross(along)
        up = up if up.z > 0 else -up
        for i in hojas:
            for j in (-0.5, 0.5):
                at = o + along * i * 0.34 + up * j * 0.56
                panel(at, at + inward, 0.31, 0.52, power, (0.96, 0.98, 1.0))

    ventana(Vector((side * 1.25, -0.12, 0.72)), Vector((0, 1, 0)), 4.2)
    if P.get("agua"):
        # Water is seen by what it mirrors: another window, fainter, where the picture meets it from the far side.
        a, b = Vector(P["mira"]), Vector(P["mira"]) - Vector(P["ojo"])
        k = (1.40 - a.y) / max(b.y, 0.3)
        ventana(Vector((max(-1.1, min(1.1, a.x + b.x * k)), 1.40, max(0.62, min(1.4, -b.z * k)))), Vector((1, 0, 0)), 1.7, (-0.5, 0.5))
    panel((-side * 1.5, -0.5, 0.7), mid, 1.0, 1.0, 1.3, (1, 0.93, 0.84), False)
elif luz == "dorada":
    cielo((0.55, 0.64, 0.95), 0.24)
    d = bpy.data.lights.new("sol", "SUN")
    d.energy, d.angle, d.color = 6.0, radians(1.6), (1.0, 0.66, 0.36)
    o = bpy.data.objects.new("sol", d)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Vector((-side * 1.0, -0.30, -0.44)).to_track_quat("-Z", "Y")
    S.collection.objects.link(o)
    panel((side * 1.6, 0.9, 0.5), mid, 0.7, 0.9, 3.0, (1, 0.62, 0.32))
elif luz == "nublado":
    cielo((0.86, 0.92, 1.0), 0.85)
    panel((side * 0.5, -0.4, 1.7), mid, 2.4, 2.0, 24.0, (0.95, 0.98, 1.0))
elif luz == "estudio":
    cielo((1, 1, 1), 0.30)
    panel((side * 0.95, -0.75, 0.95), mid, 0.75, 0.95, 26.0)
    panel((-side * 1.0, 0.62, 0.55), mid, 0.16, 1.1, 13.0, (0.93, 0.96, 1.0))
    panel((0, 0.15, 1.35), mid, 1.0, 0.6, 9.0)
    panel((-side * 1.2, -0.9, 0.4), mid, 0.9, 0.9, 3.0, seen=False)
else:
    cielo((0.10, 0.16, 0.36), 0.035)
    panel((side * 0.62, 0.16, 0.62), mid, 0.17, 0.17, 5.5, (1.0, 0.66, 0.38))
    panel((-side * 1.6, 0.4, 0.9), mid, 0.6, 1.1, 0.55, (0.42, 0.58, 1.0))

# ----------------------------------------------------------------- camera
cam = bpy.data.cameras.new("cam")
o = bpy.data.objects.new("cam", cam)
eye, to = Vector(P["ojo"]), Vector(P["mira"])
o.matrix_world = Matrix.Translation(eye) @ (to - eye).to_track_quat("-Z", "Y").to_matrix().to_4x4()
cam.sensor_width, cam.lens, cam.clip_start = 36, P["lente"], 0.01
cam.dof.use_dof, cam.dof.focus_distance, cam.dof.aperture_fstop = True, P["enfoque"], P["apertura"]
cam.dof.aperture_blades = 9
S.collection.objects.link(o)
S.camera = o

# ----------------------------------------------------------------- render
r = S.render
r.engine = "CYCLES"
S.cycles.device = "CPU"
r.threads_mode, r.threads = "FIXED", P["hilos"]
S.cycles.seed = 19
S.cycles.use_animated_seed = False
S.cycles.max_bounces, S.cycles.transmission_bounces, S.cycles.transparent_max_bounces = 14, 12, 12
S.cycles.volume_bounces = 2
S.cycles.sample_clamp_indirect = 6
S.cycles_curves.shape = "RIBBONS"
S.cycles.caustics_reflective = S.cycles.caustics_refractive = False
r.image_settings.file_format = "OPEN_EXR"
r.image_settings.color_depth = "32"
S.view_settings.view_transform = "Raw"


def tirar(path, w, h, samples, clean):
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    S.cycles.samples, S.cycles.use_adaptive_sampling, S.cycles.adaptive_threshold = samples, True, 0.02
    S.cycles.use_denoising = clean
    if clean:
        S.cycles.denoiser = "OPENIMAGEDENOISE"
    r.filepath = str(path)
    bpy.ops.render.render(write_still=True)


# Meter first, like a photographer: a small raw shot sets the exposure.
w, h = P["tamano"]
tirar(folder / "medir.exr", 120, 75, 24, False)
img = bpy.data.images.load(str(folder / "medir.exr"))
px = np.array(img.pixels[:], dtype=np.float64).reshape(-1, 4)[:, :3]
lum = px @ [0.2126, 0.7152, 0.0722]
lum = np.clip(np.nan_to_num(lum), 1e-5, np.quantile(lum, 0.985))
key = float(np.exp(np.log(lum).mean()) * 0.5 + lum.mean() * 0.5)
S.view_settings.exposure = max(-8.0, min(8.0, float(np.log2(P["expo"] / key))))
S.view_settings.view_transform = "AgX"
try:
    S.view_settings.look = "AgX - Medium High Contrast"
except TypeError:
    pass
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
r.image_settings.color_depth = "8"
S.render.dither_intensity = 0
if not P.get("cuadros"):
    tirar(folder / "foto.png", w, h, P["muestras"], True)
(folder / "dentro.json").write_text(json.dumps({"exposicion": round(S.view_settings.exposure, 3), "blender": bpy.app.version_string}))
if P.get("cuadros"):
    base = {o.name: o.matrix_world.copy() for o in SUYOS}
    print("\nISYVG LISTO", flush=True)
    for _ in sys.stdin:
        with np.load(folder / "cuadro.npz") as F:
            for i, c in enumerate(P["cosas"]):
                va = Matrix(F[f"c{i}"].tolist())
                for o in SUYOS:
                    if o["cosa"] != i:
                        continue
                    if o.type == "CURVES":
                        o.data.attributes["position"].data.foreach_set("vector", F[o["clave"]].ravel())
                        o.data.update_tag()
                    elif "ojo" in o:
                        o.matrix_world = Matrix(F[f"c{i}ojos"][o["ojo"]].tolist())
                    elif o.get("clave") in F:       # a skin that bends
                        o.data.vertices.foreach_set("co", F[o["clave"]].astype(np.float32).ravel())
                        o.data.update()
                    else:
                        o.matrix_world = va @ base[o.name]
            for n, q in enumerate(P.get("nubes", ())):     # a cloud has no shape to keep: it is made again
                me, t = NUBES[n].data, NUBES[n].modifiers[0].node_group
                mat = t.nodes["Set Material"].inputs["Material"].default_value
                bpy.data.meshes.remove(me)
                bpy.data.node_groups.remove(t)
                bpy.data.materials.remove(mat)
                NUBES[n] = nube(q | {"lo": F[q["clave"] + "lo"].tolist()}, F[q["clave"]])
            if CHARCO:
                seca(CHARCO)
                CHARCO = charco(P["agua"], F["aguav"], F["aguaf"], F["aguad"])
        tirar(folder / "foto.png", w, h, P["muestras"], True)
        print("\nISYVG CUADRO", flush=True)
