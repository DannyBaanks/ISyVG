"""Anime-style 30 s shot built only from ISyVG (scene + grammar + rig + background).

    python3 examples/anime30_gen.py OUT_DIR [FRAMES] [FIRST]

Writes OUT_DIR/drawing_NNN.isyvg: one drawing per "on twos" frame. 30 s at
24 fps = 720 frames = 360 drawings (each drawing is held for 2 frames).
Everything is deterministic: same arguments, same bytes.

Storyboard (M3, see docs/anime30_storyboard.md): 4 beats, two set-ups.
  beat 1  0-6 s   wide      presentation: slow pan right, idle, blink
  beat 2  6-14 s  wide      she notices, anticipation, raises the arm, first wave
  beat 3  14-22 s MEDIUM    CUT to a cropped medium shot: waving, smiling, blink
  beat 4  22-30 s wide      CUT back: she lowers the arm, camera cranes up, blink
Look: cel fills with ink outlines, cel shade shapes, painted background (M2),
organic rig with drawn in-betweens (M1), camera-frame cropping (Scene.clip).
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

from isyvg.brush import taper_stroke
from isyvg.easing import sample_keys
from isyvg.grammar import TreeParams, tree_symbol
from isyvg.scene import Instance, Scene, Symbol, Track, ellipse_shape, polyline_shape
from isyvg.shapes import pose_shape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anime30_background as bg  # noqa: E402  (sibling module: M2 background)
import anime30_character as rig  # noqa: E402  (sibling module: M1 rig)

W, H = 960, 540
DRAWINGS = 360          # 30 s on twos at 12 drawings/s
PAL = {
    "clear": "#00000000", "ink": "#1d1530",
    "trunk": "#4a2c2a", "blossom": "#ffb7d0", "petal": "#ffd1e3",
    "skin": "#ffe0c9", "skin_sh": "#f1bfa0", "hair": "#3b2a5a", "hair_sh": "#261a3c",
    "hair_hi": "#7a64ae", "dress": "#e56b8f", "dress_sh": "#b04a72",
    "eye": "#2b2540", "eye_hi": "#ffffff", "blush": "#ffa3b8",
    "bokeh1": "#ffd6e855", "bokeh2": "#fff4d044",
}

# ---------- storyboard -------------------------------------------------------
BEATS = [  # (name, first drawing, end drawing exclusive, set-up)
    ("presentacion", 0, 72, "wide"),
    ("saludo", 72, 168, "wide"),
    ("plano_medio", 168, 264, "medium"),
    ("cierre", 264, 360, "wide"),
]
CUTS = (168, 264)
BLINKS = (40, 150, 220, 324)     # drawing index of each closed-eye drawing
SMILE = (0.33, 0.72)             # open smile while she waves (shot time)
NECK, SHOULDER = (0.0, -120.0), (30.0, -104.0)
WIDE_FEET, WIDE_K, WIDE_LW = (360.0, 500.0), 1.0, 1.0
MED_FEET, MED_K, MED_LW = (380.0, 720.0), 3.0, 2.0   # waist-up medium shot (cropped)


def setup_at(f: int) -> str:
    for _, a, b, kind in BEATS:
        if a <= f < b:
            return kind
    raise ValueError(f"drawing {f} outside the storyboard")


# ---------- character: drawn parts (lw scales line weight per set-up) --------

def taper_shape(sid: str, pts, w0: float, w1: float, fill: str = "ink"):
    """Variable-width ink line: brush.taper_stroke's polygon as a filled Shape."""
    poly = []
    for line in taper_stroke(pts, w0, w1):
        op, *v = line.split()
        if op in ("MOVE", "LINE"):
            poly.append((float(v[0]), float(v[1])))
    return polyline_shape(sid, poly, close=True, stroke="clear", width=0.5, fill=fill)


def petal_symbol() -> Symbol:
    return Symbol("petalo", [ellipse_shape("p", 0, 0, 6, 4, stroke="clear", width=0.5,
                                           fill="petal")])


def girl_symbols(lw: float) -> list[Symbol]:
    """Organic silhouettes (Catmull-Rom poses), feet at (0,0), head centre (0,-156)."""
    ink = dict(stroke="ink", width=2.2 * lw)
    legs = [pose_shape("pierna_l", [(-16, -30), (-6, -30), (-6, -6), (-16, -6)], 3,
                       fill="skin", **ink),
            pose_shape("pierna_r", [(6, -30), (16, -30), (16, -6), (6, -6)], 3,
                       fill="skin", **ink),
            ellipse_shape("zapato_l", -12, -4, 10, 4.5, fill="hair_sh", **ink),
            ellipse_shape("zapato_r", 12, -4, 10, 4.5, fill="hair_sh", **ink)]
    neck = pose_shape("cuello", [(-8, -126), (8, -126), (9, -106), (-9, -106)], 3,
                      fill="skin_sh", **ink)
    dress = pose_shape("vestido", [(-22, -112), (0, -115), (22, -112), (33, -98),
                                   (32, -64), (52, -28), (26, -20), (0, -22), (-26, -20),
                                   (-52, -28), (-32, -64), (-33, -98)], 4, fill="dress", **ink)
    # cel shade on the side AWAY from the sun (sun is screen-right in both set-ups)
    dress_sh = pose_shape("vestido_s", [(-16, -106), (-30, -100), (-30, -64), (-47, -30),
                                        (-28, -24), (-20, -60)], 4, stroke="clear", width=0.5,
                          fill="dress_sh")
    fold = taper_shape("pliegue", [(-6, -72), (-9, -46), (-12, -24)], 1.8 * lw, 0.4 * lw)
    collar = pose_shape("cuello_marinero", [(-22, -112), (0, -115), (22, -112), (12, -100),
                                            (0, -92), (-12, -100)], 3, fill="eye_hi", **ink)
    face = pose_shape("cara", [(0, -200), (28, -196), (40, -172), (38, -146), (26, -124),
                               (0, -112), (-26, -124), (-38, -146), (-40, -172),
                               (-28, -196)], 4, fill="skin", **ink)
    face_sh = pose_shape("cara_s", [(-30, -182), (-40, -170), (-38, -146), (-26, -124),
                                    (-12, -116), (-22, -130), (-29, -150), (-31, -168)], 4,
                         stroke="clear", width=0.5, fill="skin_sh")
    # crown: smooth (Catmull-Rom); fringe: polyline on purpose, locks need sharp tips
    hair_back = pose_shape("pelo_atras", [(-50, -170), (-40, -204), (0, -220), (40, -204),
                                          (50, -170), (54, -110), (40, -80), (-40, -80),
                                          (-54, -110)], 4, fill="hair", **ink)
    fringe = polyline_shape("flequillo", [(-40, -170), (-36, -196), (-14, -208), (14, -208),
                                          (36, -196), (40, -170), (30, -176), (24, -164),
                                          (14, -178), (4, -162), (-6, -178), (-16, -164),
                                          (-24, -178), (-32, -166)],
                            stroke="ink", width=2.0 * lw, fill="hair")
    hi = pose_shape("pelo_hi", [(-26, -200), (-8, -208), (12, -207), (28, -200), (12, -203),
                                (-8, -204)], 3, stroke="clear", width=0.5, fill="hair_hi")
    # strand lines: thick at the root, fading to a point (pen pressure)
    strands = [taper_shape(f"mechon{i}", pts, 2.4 * lw, 0.3 * lw) for i, pts in enumerate([
        [(-30, -196), (-40, -170), (-46, -140)],
        [(30, -196), (42, -168), (48, -134)],
        [(-8, -214), (-22, -206), (-34, -194)]])]
    nose = polyline_shape("nariz", [(1, -141), (-1, -137)], close=False, stroke="skin_sh",
                          width=1.6 * lw, fill="none")
    blush = [ellipse_shape("rubor_l", -22, -136, 7, 3.2, stroke="clear", width=0.5,
                           fill="blush"),
             ellipse_shape("rubor_r", 22, -136, 7, 3.2, stroke="clear", width=0.5,
                           fill="blush")]
    return [Symbol("cuerpo", legs + [neck, dress, dress_sh, fold, collar]),
            Symbol("cabeza", [face, face_sh, nose]),
            Symbol("pelo_atras", [hair_back] + strands), Symbol("flequillo", [fringe, hi]),
            eye_symbol("ojo_l", -14, "open", lw), eye_symbol("ojo_r", 14, "open", lw),
            Symbol("rubor", blush), mouth_symbol("rest", lw),
            arm_symbol(0.0, lw), long_hair_symbol(0.0, lw)]


# ---------- drawn replacement poses (frame by frame, like cels) --------------

def eye_symbol(name: str, cx: float, state: str, lw: float = 1.0) -> Symbol:
    """Blink is a drawing swap (open / half / closed), not a scale: the eye
    instance pivots on the neck for head tilt, so scaling would slide it."""
    cy = -150
    out = -1.0 if cx < 0 else 1.0       # outer corner side of this eye
    # upper lash hugs the eye top and drops toward the OUTER corner (soft, not a frown)
    # tapered: thin at the inner corner, heavy at the outer corner (classic anime lash)
    lash = taper_shape(f"{name}_pest", [(cx - 6 * out, cy - 8), (cx, cy - 10),
                                        (cx + 9 * out, cy - 5)], 1.0 * lw, 3.6 * lw)
    if state == "open":
        return Symbol(name, [ellipse_shape(name, cx, cy, 6.5, 9, stroke="ink", width=1.0 * lw,
                                           fill="eye"),
                             ellipse_shape(f"{name}_b", cx + 2, cy - 4, 2.2, 2.6,
                                           stroke="clear", width=0.5, fill="eye_hi"),
                             lash])
    if state == "half":
        return Symbol(name, [ellipse_shape(name, cx, cy + 3, 6.5, 4.5, stroke="ink",
                                           width=1.0 * lw, fill="eye"),
                             polyline_shape(f"{name}_pest", [(cx - 8, cy - 1), (cx, cy - 3),
                                                             (cx + 8, cy - 1)],
                                            close=False, stroke="ink", width=2.4 * lw,
                                            fill="none")])
    if state == "closed":
        return Symbol(name, [polyline_shape(name, [(cx - 8, cy + 1), (cx, cy + 5),
                                                   (cx + 8, cy + 1)],
                                            close=False, stroke="ink", width=2.4 * lw,
                                            fill="none")])
    raise ValueError(f"unknown eye state {state!r}")


def mouth_symbol(state: str, lw: float = 1.0) -> Symbol:
    if state == "rest":
        return Symbol("boca", [taper_shape("boca", [(-4, -126), (0, -123), (4, -126)],
                                           0.6 * lw, 1.6 * lw)])
    if state == "smile":
        return Symbol("boca", [pose_shape("boca", [(-7, -128), (7, -128), (4, -121),
                                                    (0, -119), (-4, -121)], 3,
                                          stroke="ink", width=1.4 * lw, fill="dress_sh")])
    raise ValueError(f"unknown mouth state {state!r}")


def eye_state(f: int) -> str:
    d = min(abs(f - b) for b in BLINKS)
    return "closed" if d == 0 else "half" if d == 1 else "open"


def mouth_state(t: float) -> str:
    return "smile" if SMILE[0] <= t <= SMILE[1] else "rest"


def arm_symbol(t: float, lw: float = 1.0) -> Symbol:
    """M1: in-between arm for shot time t (bone-space origin = shoulder)."""
    return Symbol("brazo", [pose_shape("brazo", rig.arm_loop_at(t), 4,
                                       stroke="ink", width=2.0 * lw, fill="skin")])


def long_hair_symbol(t: float, lw: float = 1.0) -> Symbol:
    """M1: flowing back hair for shot time t (origin = neck)."""
    return Symbol("pelo_largo", [pose_shape("pelo_largo", rig.hair_loop_at(t), 4,
                                            stroke="ink", width=2.2 * lw, fill="hair_sh")])


def character_state(f: int) -> tuple:
    """What the character looks like at drawing f (used by the storyboard gates)."""
    t = f / DRAWINGS
    tip = rig.arm_loop_at(t)[5]
    return (eye_state(f), mouth_state(t), round(tip[0] / 8), round(tip[1] / 8))


# ---------- tracks -----------------------------------------------------------

def eased_track(target, prop, pts, names):
    """Expand coarse keys with an easing per segment into 13 keys per segment."""
    keys = []
    for (t0, v0), (t1, v1), nm in zip(pts, pts[1:], names):
        for k in range(13):
            u = k / 12
            t = t0 + (t1 - t0) * u
            keys.append((t, sample_keys([(t0, v0), (t1, v1)], t, [nm])))
    dedup = []  # each segment already ends with its own endpoint; drop duplicate times
    for t, v in keys:
        if not dedup or t > dedup[-1][0]:
            dedup.append((t, v))
    return Track(target, prop, dedup)


def sway_keys(amp: float, phase: float, cycles: float, step: int = 36, base: float = 0.0):
    return [(k / step, base + amp * math.sin(2 * math.pi * cycles * k / step + phase))
            for k in range(step + 1)]


# ---------- set-ups ------------------------------------------------------------

def add_girl(sc: Scene, feet: tuple[float, float], k: float, z: float = 0.9) -> None:
    """Place the rigged girl with her feet at `feet`, uniformly scaled by k.

    Parts pivot on different points (neck, shoulder), and the scene applies
    pivot + (p - pivot) * k + T. For the whole figure to scale about the feet,
    T = feet + pivot * (k - 1) for parts whose symbol is in figure space, and
    T = feet + origin * k for parts drawn around their own origin (arm, hair).
    """
    fx, fy = feet
    sc.add_instance(Instance("pelo_largo", "pelo_largo", "personaje", z=z, pivot=(0, 0),
                             tx=fx + NECK[0] * k, ty=fy + NECK[1] * k, scale=k))
    for nm, piv in [("pelo_atras", NECK), ("cuerpo", (0.0, 0.0)), ("cabeza", NECK),
                    ("flequillo", NECK), ("rubor", NECK), ("ojo_l", NECK), ("ojo_r", NECK),
                    ("boca", NECK)]:
        sc.add_instance(Instance(nm, nm, "personaje", z=z, pivot=piv,
                                 tx=fx + piv[0] * (k - 1), ty=fy + piv[1] * (k - 1), scale=k))
    sc.add_instance(Instance("brazo", "brazo", "personaje", z=z, pivot=(0, 0),
                             tx=fx + SHOULDER[0] * k, ty=fy + SHOULDER[1] * k, scale=k))
    # head tilt about the neck (degrees): crown, face, fringe, eyes, mouth, blush
    tilt = [(0.0, 0.0), (0.18, 0.0), (0.26, 6.0), (0.50, 6.0), (0.58, -4.0),
            (0.78, -4.0), (0.86, 0.0), (1.0, 0.0)]
    for nm in ("pelo_atras", "cabeza", "flequillo", "ojo_l", "ojo_r", "boca", "rubor"):
        sc.add_track(Track(nm, "rot", tilt))
    sc.add_track(Track("pelo_largo", "rot", follow_through(tilt)))
    sc.add_track(Track("cuerpo", "scale", sway_keys(0.012 * k, 0.0, 2.0, 24, base=k)))


HAIR_LAG = 3 / DRAWINGS        # hair reacts 3 drawings (0.25 s) after the head
HAIR_OVERSHOOT = 0.3           # ... swings 30 % past the new angle ...
HAIR_SETTLE = 0.04             # ... and settles back within 1.2 s


def follow_through(keys: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Secondary motion: the same keys, delayed, with overshoot and settle."""
    out = [keys[0]]
    for (_, v0), (t1, v1) in zip(keys, keys[1:]):
        t = min(t1 + HAIR_LAG, 1.0)
        if v1 != v0 and t + HAIR_SETTLE < 1.0:
            out.append((t, v1 + HAIR_OVERSHOOT * (v1 - v0)))
            out.append((t + HAIR_SETTLE, v1))
        elif t > out[-1][0]:
            out.append((t, v1))
    return out


def add_petals(sc: Scene, seed: int, n: int, scale: float, z: float) -> None:
    rng = random.Random(seed)
    for i in range(n):
        x0, y0 = rng.uniform(90, W - 90), rng.uniform(40, 200)
        nm = f"petalo{i}"
        sc.add_instance(Instance(nm, "petalo", "primer_plano", z=z, tx=x0, ty=y0,
                                 scale=scale * (0.8 + 0.4 * rng.random())))
        y1 = min(y0 + 160 + 200 * rng.random(), H - 40)
        sc.add_track(Track(nm, "ty", [(0.0, y0), (1.0, y1)]))
        amp = min(14 + 10 * rng.random(), x0 - 20, W - 20 - x0)  # tx tracks are absolute
        sc.add_track(Track(nm, "tx", sway_keys(amp, rng.random() * 6,
                                               2 + rng.randrange(3), base=x0)))


def build_wide() -> Scene:
    pal = {**PAL, **bg.palette()}
    sc = Scene(W, H, "#6f9fe6", pal, loop=False, clip=True)
    for sym in bg.background_symbols() + [petal_symbol(), tree_symbol("sakura", 4, TreeParams(
            depth=5, trunk=95.0, decay=0.72, split=0.9, spread=(0.3, 0.7),
            width=7.0, stroke="trunk", leaf="blossom", leaf_size=7.0))] + girl_symbols(WIDE_LW):
        sc.add_symbol(sym)
    sc.add_instance(Instance("cielo", "cielo", "fondo", z=0.0))
    sc.add_instance(Instance("sol", "sol", "cielo", z=0.0, tx=bg.SUN[0], ty=bg.SUN[1]))
    sc.add_instance(Instance("nube1", "nube", "cielo", z=0.05, tx=180, ty=90, scale=0.9))
    sc.add_instance(Instance("nube2", "nube", "cielo", z=0.08, tx=640, ty=190, scale=0.7))
    sc.add_instance(Instance("lejos", "sierra_lejos", "montes", z=0.0))
    sc.add_instance(Instance("niebla_lejos", "niebla_lejos", "montes", z=0.0))
    sc.add_instance(Instance("cerca", "sierra_cerca", "montes", z=0.0))
    sc.add_instance(Instance("niebla_baja", "niebla_baja", "montes", z=0.0))
    sc.add_instance(Instance("colina", "colina", "suelo", z=0.0))
    sc.add_instance(Instance("arbol", "sakura", "primer_plano", z=0.7, pivot=(0, 0),
                             tx=700, ty=470, scale=0.9))
    add_girl(sc, WIDE_FEET, WIDE_K)
    add_petals(sc, 21, 10, 1.0, 0.85)
    # camera move 1: slow pan right through beats 1-2, then hold
    t_cut1, t_cut2 = CUTS[0] / DRAWINGS, CUTS[1] / DRAWINGS
    sc.add_track(eased_track("camera", "cam_x", [(0.0, 0.0), (t_cut1, 24.0), (1.0, 24.0)],
                             ["ease_in_out_cubic", "linear"]))
    # camera move 2: crane up in beat 4 (near layers sink, parallax by depth)
    sc.add_track(eased_track("camera", "cam_y", [(0.0, 0.0), (t_cut2, 0.0), (1.0, 34.0)],
                             ["linear", "ease_in_out_cubic"]))
    sc.add_track(Track("nube1", "tx", [(0, 180), (1, 300)]))
    sc.add_track(Track("nube2", "tx", [(0, 640), (1, 560)]))
    sc.add_track(Track("sol", "scale", sway_keys(0.04, 0.0, 1.0, 24, base=1.0)))
    return sc


def bokeh_symbol() -> Symbol:
    rng = random.Random(7)
    shapes = []
    for i in range(14):
        x, y, r = rng.uniform(30, W - 30), rng.uniform(30, H - 30), rng.uniform(14, 40)
        shapes.append(ellipse_shape(f"b{i}", x, y, r, r, stroke="clear", width=0.5,
                                    fill="bokeh1" if i % 2 else "bokeh2"))
    return Symbol("bokeh", shapes)


def build_medium() -> Scene:
    """Waist-up medium shot: the body leaves the bottom edge, so clip=True crops it."""
    pal = {**PAL, **bg.palette()}
    sc = Scene(W, H, "#6f9fe6", pal, loop=False, clip=True)
    for sym in [bg.sky_symbol(), bg.sun_symbol(), bokeh_symbol(), petal_symbol()] + \
            girl_symbols(MED_LW):
        sc.add_symbol(sym)
    sc.add_instance(Instance("cielo", "cielo", "fondo", z=0.0))
    sc.add_instance(Instance("sol", "sol", "cielo", z=0.0, tx=760, ty=170, scale=1.6))
    sc.add_instance(Instance("bokeh", "bokeh", "cielo", z=0.1))
    add_girl(sc, MED_FEET, MED_K)
    add_petals(sc, 33, 8, 2.4, 0.95)
    sc.add_track(Track("bokeh", "tx", [(0.0, 0.0), (1.0, -60.0)]))  # slow drift
    return sc


class Shot:
    """The two set-ups of the shot (plain class: loadable by file path in tests)."""

    def __init__(self, wide: Scene, medium: Scene):
        self.wide = wide
        self.medium = medium

    @property
    def loop(self) -> bool:
        return self.wide.loop or self.medium.loop


def build() -> Shot:
    return Shot(build_wide(), build_medium())


def drawing(shot: Shot, f: int) -> str:
    """Frame by frame: pick the set-up for this beat, swap in this drawing's
    in-between silhouettes (arm, hair, eyes, mouth), then emit."""
    t = f / DRAWINGS
    setup = setup_at(f)
    sc, lw = (shot.medium, MED_LW) if setup == "medium" else (shot.wide, WIDE_LW)
    sc.symbols["brazo"] = arm_symbol(t, lw)
    sc.symbols["pelo_largo"] = long_hair_symbol(t, lw)
    sc.symbols["ojo_l"] = eye_symbol("ojo_l", -14, eye_state(f), lw)
    sc.symbols["ojo_r"] = eye_symbol("ojo_r", 14, eye_state(f), lw)
    sc.symbols["boca"] = mouth_symbol(mouth_state(t), lw)
    return sc.frame_program(f, DRAWINGS)


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    out = Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    frames = int(argv[2]) if len(argv) > 2 else DRAWINGS
    first = int(argv[3]) if len(argv) > 3 else 0
    shot = build()
    for f in range(first, first + frames):
        (out / f"drawing_{f:03d}.isyvg").write_text(drawing(shot, f), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
