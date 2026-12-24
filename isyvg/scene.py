"""Scene layer v0 (2.5D): reusable symbols, instances, timeline, parallax.

A scene is compiled, frame by frame, into a plain ISyVG program. The core
(core.py / svg.py) is untouched: its ops, rounding, DENY rules and golden
outputs stay the same. Everything here is pure Python, deterministic, and
fails closed: any problem raises SceneError and nothing is emitted.

Model
-----
* Symbol: named list of shapes in local coordinates (reusable).
* Instance: one placement of a symbol: pivot, rotation (deg), scale,
  translation, layer name and depth z in [0, 1] (0 = far, 1 = near).
* Track: a value over one loop (t in [0, 1]) for an instance property
  (tx, ty, rot, scale) or for the camera (cam_x, cam_y). Linear interpolation
  between keys. A loop must close: value(0) == value(1).
* Parallax: an instance is shifted by camera * z, so near things move more.

Evaluation is pure: frame(i, n) depends only on (scene, i, n).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation

from .core import HEX_RE, NAME_RE, RESERVED_ID_RE

Q = Decimal("0.001")

MAX_INSTANCES = 64
MAX_SHAPES = 4000          # shapes emitted per frame
MAX_SEGMENTS = 40000       # segments emitted per frame
PROPS = ("tx", "ty", "rot", "scale", "cam_x", "cam_y")
SEG_ARITY = {"LINE": 2, "QUAD": 4, "CURVE": 6}


class SceneError(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


@dataclass
class Shape:
    id: str
    start: tuple[float, float]
    segs: list[tuple]           # ("LINE", x, y) | ("QUAD", x1,y1,x,y) | ("CURVE", 6)
    stroke: str = "clear"
    width: float = 1.0
    fill: str = "none"
    close: bool = True


@dataclass
class Symbol:
    name: str
    shapes: list[Shape]


@dataclass
class Instance:
    id: str
    symbol: str
    layer: str
    z: float = 0.0
    pivot: tuple[float, float] = (0.0, 0.0)
    tx: float = 0.0
    ty: float = 0.0
    rot: float = 0.0
    scale: float = 1.0


@dataclass
class Track:
    target: str                 # instance id, or "camera"
    prop: str                   # one of PROPS
    keys: list[tuple[float, float]]  # (t in [0,1], value), sorted by t


@dataclass
class Scene:
    width: int
    height: int
    background: str
    palette: dict[str, str]
    symbols: dict[str, Symbol] = field(default_factory=dict)
    instances: list[Instance] = field(default_factory=list)
    tracks: list[Track] = field(default_factory=list)
    loop: bool = True           # False: one-shot shot, tracks need not return to start
    clip: bool = False          # True: crop geometry to the camera frame (frame_clip)

    # ------------------------------------------------------------ building
    def add_symbol(self, sym: Symbol) -> None:
        if not isinstance(getattr(sym, "name", None), str) or not sym.name:
            raise SceneError("BAD_SYMBOL", repr(getattr(sym, "name", sym)))
        if sym.name in self.symbols:
            raise SceneError("DUP_SYMBOL", sym.name)
        self.symbols[sym.name] = sym

    def add_instance(self, inst: Instance) -> None:
        if not isinstance(getattr(inst, "id", None), str) or not NAME_RE.match(inst.id):
            raise SceneError("BAD_ID", repr(getattr(inst, "id", inst)))
        if len(self.instances) >= MAX_INSTANCES:
            raise SceneError("BUDGET_INSTANCES", str(MAX_INSTANCES))
        if any(i.id == inst.id for i in self.instances):
            raise SceneError("DUP_INSTANCE", inst.id)
        self.instances.append(inst)

    def add_track(self, tr: Track) -> None:
        if tr.prop not in PROPS:
            raise SceneError("BAD_PROP", repr(tr.prop))
        self.tracks.append(tr)

    # ---------------------------------------------------------- checking
    def validate(self) -> None:
        if (isinstance(self.width, bool) or isinstance(self.height, bool)
                or not isinstance(self.width, int) or not isinstance(self.height, int)
                or not (16 <= self.width <= 2000 and 16 <= self.height <= 2000)):
            raise SceneError("BAD_CANVAS", f"{self.width!r}x{self.height!r}")
        if not isinstance(self.background, str) or not HEX_RE.match(self.background):
            raise SceneError("BAD_BACKGROUND", repr(self.background))
        if not isinstance(self.palette, dict):
            raise SceneError("BAD_PALETTE", repr(self.palette))
        for name, hex_ in self.palette.items():
            if not isinstance(name, str) or not NAME_RE.match(name) or name == "none":
                raise SceneError("BAD_PALETTE_NAME", repr(name))
            if not isinstance(hex_, str) or not HEX_RE.match(hex_):
                raise SceneError("BAD_PALETTE_COLOR", f"{name}={hex_!r}")
        if not isinstance(self.symbols, dict) or not isinstance(self.instances, list) or not isinstance(self.tracks, list):
            raise SceneError("BAD_SCENE", "symbols/instances/tracks have the wrong type")
        ids = set()
        for inst in self.instances:
            if not isinstance(getattr(inst, "id", None), str) or not NAME_RE.match(inst.id):
                raise SceneError("BAD_ID", repr(getattr(inst, "id", inst)))
            if inst.id in ids:
                raise SceneError("DUP_INSTANCE", inst.id)
            ids.add(inst.id)
            if not isinstance(inst.symbol, str) or inst.symbol not in self.symbols:
                raise SceneError("MISSING_SYMBOL", f"{inst.id} -> {inst.symbol!r}")
            if not isinstance(inst.layer, str) or not NAME_RE.match(inst.layer):
                raise SceneError("BAD_LAYER", f"{inst.id} layer={inst.layer!r}")
            _finite(inst.z, inst.id)
            if not 0.0 <= float(inst.z) <= 1.0:
                raise SceneError("BAD_DEPTH", f"{inst.id} z={inst.z}")
            if not (isinstance(inst.pivot, (tuple, list)) and len(inst.pivot) == 2):
                raise SceneError("BAD_PIVOT", f"{inst.id} pivot={inst.pivot!r}")
            for v in (inst.tx, inst.ty, inst.rot, inst.scale, *inst.pivot):
                _finite(v, inst.id)
            if float(inst.scale) <= 0:
                raise SceneError("BAD_SCALE", f"{inst.id} scale={inst.scale}")
        for tr in self.tracks:
            if not isinstance(getattr(tr, "target", None), str) or (tr.target != "camera" and tr.target not in ids):
                raise SceneError("UNKNOWN_TARGET", repr(getattr(tr, "target", tr)))
            if tr.prop not in PROPS:
                raise SceneError("BAD_PROP", repr(tr.prop))
            if (tr.prop.startswith("cam_")) != (tr.target == "camera"):
                raise SceneError("BAD_TRACK_TARGET", f"{tr.target}.{tr.prop}")
            if not isinstance(tr.keys, (list, tuple)) or not tr.keys:
                raise SceneError("EMPTY_TRACK", f"{tr.target}.{tr.prop}")
            for key in tr.keys:
                if not (isinstance(key, (tuple, list)) and len(key) == 2):
                    raise SceneError("BAD_KEYS", f"{tr.target}.{tr.prop} key={key!r}")
                _finite(key[0], f"{tr.target}.{tr.prop}")
                _finite(key[1], f"{tr.target}.{tr.prop}")
            ts = [float(t) for t, _ in tr.keys]
            if ts != sorted(ts) or ts[0] < 0.0 or ts[-1] > 1.0 or len(set(ts)) != len(ts):
                raise SceneError("BAD_KEYS", f"{tr.target}.{tr.prop}")
            if self.loop and len(tr.keys) > 1 and abs(tr.keys[0][1] - tr.keys[-1][1]) > 1e-9:
                if tr.keys[0][0] == 0.0 and tr.keys[-1][0] == 1.0:
                    raise SceneError("LOOP_DISCONTINUOUS", f"{tr.target}.{tr.prop}")
        for sym in self.symbols.values():
            if not isinstance(getattr(sym, "shapes", None), (list, tuple)):
                raise SceneError("BAD_SYMBOL", repr(getattr(sym, "name", sym)))
            names = []
            for s in sym.shapes:
                if not isinstance(getattr(s, "id", None), str) or not NAME_RE.match(s.id):
                    raise SceneError("BAD_ID", f"{sym.name}.{getattr(s, 'id', s)!r}")
                names.append(s.id)
                for inst in self.instances:
                    if inst.symbol == sym.name:
                        full = f"{inst.id}_{s.id}"
                        if len(full) > 64 or RESERVED_ID_RE.match(full):
                            raise SceneError("BAD_ID", full)
                if not _color_ok(s.stroke, allow_none=False):
                    raise SceneError("BAD_STROKE", f"{sym.name}.{s.id} stroke={s.stroke!r}")
                if not _color_ok(s.fill, allow_none=True):
                    raise SceneError("BAD_FILL", f"{sym.name}.{s.id} fill={s.fill!r}")
                _finite(s.width, f"{sym.name}.{s.id}")
                if not 0 < float(s.width) <= min(self.width, self.height):
                    raise SceneError("BAD_WIDTH", f"{sym.name}.{s.id} width={s.width!r}")
                if not isinstance(s.close, bool):
                    raise SceneError("BAD_SHAPE", f"{sym.name}.{s.id} close={s.close!r}")
                if not (isinstance(s.start, (tuple, list)) and len(s.start) == 2):
                    raise SceneError("BAD_SHAPE", f"{sym.name}.{s.id} start={s.start!r}")
                for v in s.start:
                    _finite(v, f"{sym.name}.{s.id}")
                if not isinstance(s.segs, (list, tuple)):
                    raise SceneError("BAD_SHAPE", f"{sym.name}.{s.id} segs={s.segs!r}")
                for seg in s.segs:
                    if not (isinstance(seg, (tuple, list)) and seg and seg[0] in SEG_ARITY
                            and len(seg) == SEG_ARITY[seg[0]] + 1):
                        raise SceneError("BAD_SEGMENT", f"{sym.name}.{s.id} seg={seg!r}")
                    for v in seg[1:]:
                        _finite(v, f"{sym.name}.{s.id}")
            if len(set(names)) != len(names):
                raise SceneError("DUP_SHAPE", sym.name)

    # --------------------------------------------------------- evaluation
    def value(self, target: str, prop: str, t: float, default: float) -> float:
        """Linear interpolation over one loop; t in [0, 1)."""
        for tr in self.tracks:
            if tr.target == target and tr.prop == prop:
                return _sample(tr.keys, t)
        return default

    def frame_program(self, frame: int, frames: int) -> str:
        """ISyVG program text for one frame of an `frames`-frame loop."""
        if (isinstance(frame, bool) or isinstance(frames, bool)
                or not isinstance(frame, int) or not isinstance(frames, int)
                or frames < 1 or not 0 <= frame < frames):
            raise SceneError("BAD_FRAME", f"{frame!r}/{frames!r}")
        self.validate()
        t = frame / frames
        cam_x = self.value("camera", "cam_x", t, 0.0)
        cam_y = self.value("camera", "cam_y", t, 0.0)
        out: list[str] = [
            f"# scene v0 frame {frame}/{frames}",
            f"CANVAS {self.width} {self.height} {self.background}",
        ]
        out += [f"COLOR {name} {hex_}" for name, hex_ in self.palette.items()]

        shapes_n = segs_n = 0
        order = sorted(range(len(self.instances)),
                       key=lambda k: (self.instances[k].z, k))  # far first, stable
        last_layer = None
        for k in order:
            inst = self.instances[k]
            sym = self.symbols[inst.symbol]
            if inst.layer != last_layer:
                out.append(f"LAYER {inst.layer}")
                last_layer = inst.layer
            tx = self.value(inst.id, "tx", t, inst.tx) + cam_x * inst.z
            ty = self.value(inst.id, "ty", t, inst.ty) + cam_y * inst.z
            rot = self.value(inst.id, "rot", t, inst.rot)
            sc = self.value(inst.id, "scale", t, inst.scale)
            if sc <= 0:
                raise SceneError("BAD_SCALE", f"{inst.id} at t={t:.3f}")
            for shape in sym.shapes:
                shapes_n += 1
                segs_n += len(shape.segs) + 1
                if shapes_n > MAX_SHAPES or segs_n > MAX_SEGMENTS:
                    raise SceneError("BUDGET_SHAPES", f"frame {frame}")
                if self.clip:
                    out += _emit_shape_clipped(inst, shape, rot, sc, tx, ty,
                                               float(self.width), float(self.height))
                else:
                    out += _emit_shape(inst, shape, rot, sc, tx, ty)
        out.append("SAVE scene.svg")
        return "\n".join(out) + "\n"


# ----------------------------------------------------------------- helpers
def _finite(v: float, where: str) -> None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise SceneError("NON_FINITE", f"{where}={v!r}")
    try:
        ok = math.isfinite(float(v))
    except OverflowError:  # an int too large to be a coordinate
        ok = False
    if not ok:
        raise SceneError("NON_FINITE", f"{where}={v!r}")


def _color_ok(v, allow_none: bool) -> bool:
    return isinstance(v, str) and (bool(HEX_RE.match(v)) or bool(NAME_RE.match(v))
                                   and (allow_none or v != "none"))


def _sample(keys: list[tuple[float, float]], t: float) -> float:
    if len(keys) == 1:
        return keys[0][1]
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return v0 + (v1 - v0) * u
    return keys[-1][1]


def _q(v: float) -> str:
    _finite(v, "coordinate")
    try:
        s = format(Decimal(repr(float(v))).quantize(Q, rounding=ROUND_HALF_EVEN), "f")
    except (InvalidOperation, ValueError, OverflowError):
        raise SceneError("NON_FINITE", f"coordinate={v!r}") from None
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _xf(x: float, y: float, inst: Instance, rot: float, sc: float,
        tx: float, ty: float) -> tuple[float, float]:
    px, py = inst.pivot
    dx, dy = (x - px) * sc, (y - py) * sc
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    return (px + dx * ca - dy * sa + tx, py + dx * sa + dy * ca + ty)


def _emit_shape(inst: Instance, shape: Shape, rot: float, sc: float,
                tx: float, ty: float) -> list[str]:
    def p(x, y):
        return _xf(x, y, inst, rot, sc, tx, ty)

    lines = [f"COLOR {shape.stroke}", f"WIDTH {_q(shape.width)}",
             f"FILL {shape.fill}", "CAP round", "JOIN round", "PEN up"]
    sx, sy = p(*shape.start)
    lines.append(f"MOVE {_q(sx)} {_q(sy)}")
    lines.append(f"ID {inst.id}_{shape.id}")
    for seg in shape.segs:
        kind, *pts = seg
        flat: list[float] = []
        for i in range(0, len(pts), 2):
            flat += p(pts[i], pts[i + 1])
        lines.append(" ".join([kind, *(_q(v) for v in flat)]))
    lines.append("CLOSE" if shape.close else "PEN up")
    return lines


def _emit_shape_clipped(inst: Instance, shape: Shape, rot: float, sc: float,
                        tx: float, ty: float, w: float, h: float) -> list[str]:
    """Like _emit_shape, but crops to the frame. Shapes whose transformed CONTROL
    points are all inside are emitted unchanged (a Bezier stays inside the hull of
    its control points), so uncropped scenes keep byte-identical output."""
    from .frame_clip import clip_polygon, clip_polyline, flatten, inside_all

    def p(x, y):
        return _xf(x, y, inst, rot, sc, tx, ty)

    start = p(*shape.start)
    segs = []
    ctrl = [start]
    for kind, *pts in shape.segs:
        xy = [p(pts[i], pts[i + 1]) for i in range(0, len(pts), 2)]
        ctrl += xy
        segs.append((kind, *[v for q in xy for v in q]))
    if inside_all(ctrl, w, h):
        return _emit_shape(inst, shape, rot, sc, tx, ty)
    poly = flatten(start, segs)
    head = [f"COLOR {shape.stroke}", f"WIDTH {_q(shape.width)}",
            f"FILL {shape.fill}", "CAP round", "JOIN round", "PEN up"]
    if shape.close:
        kept = clip_polygon(poly, w, h)
        if not kept:
            return []
        lines = head + [f"MOVE {_q(kept[0][0])} {_q(kept[0][1])}",
                        f"ID {inst.id}_{shape.id}"]
        lines += [f"LINE {_q(x)} {_q(y)}" for x, y in kept[1:]]
        return lines + ["CLOSE"]
    lines = []
    for k, piece in enumerate(clip_polyline(poly, w, h)):
        lines += head + [f"MOVE {_q(piece[0][0])} {_q(piece[0][1])}",
                         f"ID {inst.id}_{shape.id}" + (f"_{k}" if k else "")]
        lines += [f"LINE {_q(x)} {_q(y)}" for x, y in piece[1:]] + ["PEN up"]
    return lines


# ------------------------------------------------------- shape helpers
K = 0.5523


def ellipse_shape(sid: str, cx: float, cy: float, rx: float, ry: float, **style) -> Shape:
    kx, ky = rx * K, ry * K
    segs = [
        ("CURVE", cx + rx, cy + ky, cx + kx, cy + ry, cx, cy + ry),
        ("CURVE", cx - kx, cy + ry, cx - rx, cy + ky, cx - rx, cy),
        ("CURVE", cx - rx, cy - ky, cx - kx, cy - ry, cx, cy - ry),
        ("CURVE", cx + kx, cy - ry, cx + rx, cy - ky, cx + rx, cy),
    ]
    return Shape(sid, (cx + rx, cy), segs, **style)


def polyline_shape(sid: str, pts: list[tuple[float, float]], close: bool = True,
                   **style) -> Shape:
    if not isinstance(pts, (list, tuple)) or not pts:
        raise SceneError("BAD_SHAPE", "polyline needs at least one point")
    for p in pts:
        if not (isinstance(p, (tuple, list)) and len(p) == 2):
            raise SceneError("BAD_SHAPE", f"point={p!r}")
        _finite(p[0], sid if isinstance(sid, str) else "polyline")
        _finite(p[1], sid if isinstance(sid, str) else "polyline")
    return Shape(sid, tuple(pts[0]), [("LINE", x, y) for x, y in pts[1:]], close=close, **style)
