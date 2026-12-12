"""Anime-style 30 s shot built only from ISyVG scene v0 + the grammar tree.

    python3 examples/anime30_gen.py OUT_DIR [FRAMES] [FIRST]

Writes OUT_DIR/drawing_NNN.isyvg: one drawing per "on twos" frame. 30 s at
24 fps = 720 outputs = 360 drawings (each drawing is held for 2 frames).
Everything is deterministic: same arguments, same bytes.

Look: flat cel fills, one ink outline per part (stroke=ink on every fill),
a second shade shape for cel shading, parallax camera, sakura tree from the
grammar, blinking, hair sway, breathing, falling petals.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

from isyvg.easing import sample_keys
from isyvg.grammar import TreeParams, tree_symbol
from isyvg.scene import Instance, Scene, Symbol, Track, ellipse_shape, polyline_shape
from isyvg.shapes import pose_shape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anime30_character as rig  # noqa: E402  (sibling module: M1 rig)

W, H = 960, 540
DRAWINGS = 360          # 30 s on twos at 12 drawings/s
PAL = {
    "clear": "#00000000", "ink": "#1d1530",
    "sky_top": "#8fb8ef", "sky_mid": "#cfe3ff", "sky_low": "#ffd9e6", "sky_glow": "#ffe9c7",
    "sun": "#fff3c4", "halo": "#ffe39a",
    "mtn_far": "#9aaee0", "mtn_near": "#6f86c4",
    "hill": "#79b86f", "hill_sh": "#4f8553", "grass": "#5e9c5e",
    "trunk": "#4a2c2a", "blossom": "#ffb7d0", "blossom2": "#f58fb6", "light": "#ffe6f0",
    "petal": "#ffd1e3", "cloud": "#ffffff", "cloud_sh": "#dcd0f0",
    "skin": "#ffe0c9", "skin_sh": "#f1bfa0", "hair": "#3b2a5a", "hair_sh": "#261a3c",
    "hair_hi": "#7a64ae", "dress": "#e56b8f", "dress_sh": "#b04a72",
    "eye": "#2b2540", "eye_hi": "#ffffff", "blush": "#ffa3b8",
}
PANEL = 0.02  # depth step used to place layers; camera parallax scales with depth


# ---------- static symbols -------------------------------------------------

def rect(sid: str, x0, y0, x1, y1, **style) -> Symbol:
    return polyline_shape(sid, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], **style)


def sky_symbol() -> Symbol:
    bands = [("sky_top", 0, 150), ("sky_mid", 150, 280), ("sky_low", 280, 380),
             ("sky_glow", 380, H)]
    shapes = [rect(f"s{i}", 0, y0, W, y1, stroke="clear", width=0.5, fill=c)
              for i, (c, y0, y1) in enumerate(bands)]
    return Symbol("cielo", shapes)


def sun_symbol() -> Symbol:
    return Symbol("sol", [ellipse_shape("halo", 0, 0, 84, 84, stroke="clear", width=0.5,
                                        fill="halo"),
                          ellipse_shape("sol", 0, 0, 40, 40, stroke="clear", width=0.5,
                                        fill="sun")])


def cloud_symbol(name: str) -> Symbol:
    return Symbol(name, [
        ellipse_shape("c", 0, 0, 80, 22, stroke="ink", width=1.6, fill="cloud"),
        ellipse_shape("c2", 26, -14, 46, 24, stroke="ink", width=1.6, fill="cloud"),
        ellipse_shape("c3", -34, -6, 34, 16, stroke="ink", width=1.6, fill="cloud"),
        polyline_shape("cs", [(-80, 10), (80, 10), (80, 18), (-80, 18)], close=True,
                       stroke="clear", width=0.5, fill="cloud_sh"),
    ])


def range_symbol(name: str, fill: str, base: float, amp: float, seed: int) -> Symbol:
    rng = random.Random(seed)
    pts = []
    x = 0.0
    while x <= W:
        y = base - amp * (0.5 + 0.5 * math.sin(x * 0.011 + seed)) - amp * 0.4 * rng.random()
        pts.append((x, max(0.0, min(float(H), y))))
        x += 60 + 40 * rng.random()
    pts.append((float(W), float(H)))
    pts.append((0.0, float(H)))
    return Symbol(name, [polyline_shape("m", pts, stroke="clear", width=0.5, fill=fill)])


def hill_symbol() -> Symbol:
    pts = [(0, 470), (200, 455), (480, 468), (760, 452), (W, 470), (W, H),
           (0, H)]
    return Symbol("colina", [polyline_shape("h", pts, stroke="ink", width=1.4, fill="hill")])


def petal_symbol() -> Symbol:
    return Symbol("petalo", [ellipse_shape("p", 0, 0, 6, 4, stroke="clear", width=0.5,
                                           fill="petal")])


# ---------- character rig: separate instances, rotated about pivots --------

def girl_symbols() -> list[Symbol]:
    """Organic silhouettes (Catmull-Rom poses), feet at (0,0), head centre (0,-156)."""
    ink = dict(stroke="ink", width=2.2)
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
    dress_sh = pose_shape("vestido_s", [(16, -106), (30, -100), (30, -64), (47, -30),
                                        (28, -24), (20, -60)], 4, stroke="clear", width=0.5,
                          fill="dress_sh")
    fold = polyline_shape("pliegue", [(6, -72), (9, -46), (12, -24)], close=False,
                          stroke="ink", width=1.2, fill="none")
    collar = pose_shape("cuello_marinero", [(-22, -112), (0, -115), (22, -112), (12, -100),
                                            (0, -92), (-12, -100)], 3, fill="eye_hi", **ink)
    face = pose_shape("cara", [(0, -200), (28, -196), (40, -172), (38, -146), (26, -124),
                               (0, -112), (-26, -124), (-38, -146), (-40, -172),
                               (-28, -196)], 4, fill="skin", **ink)
    face_sh = pose_shape("cara_s", [(30, -182), (40, -170), (38, -146), (26, -124),
                                    (12, -116), (22, -130), (29, -150), (31, -168)], 4,
                         stroke="clear", width=0.5, fill="skin_sh")
    # crown: smooth (Catmull-Rom); fringe: polyline on purpose, locks need sharp tips
    hair_back = pose_shape("pelo_atras", [(-50, -170), (-40, -204), (0, -220), (40, -204),
                                          (50, -170), (54, -110), (40, -80), (-40, -80),
                                          (-54, -110)], 4, stroke="ink", width=2.2,
                           fill="hair")
    fringe = polyline_shape("flequillo", [(-40, -170), (-36, -196), (-14, -208), (14, -208),
                                          (36, -196), (40, -170), (30, -176), (24, -164),
                                          (14, -178), (4, -162), (-6, -178), (-16, -164),
                                          (-24, -178), (-32, -166)],
                            stroke="ink", width=2.0, fill="hair")
    hi = pose_shape("pelo_hi", [(-26, -200), (-8, -208), (12, -207), (28, -200), (12, -203),
                                (-8, -204)], 3, stroke="clear", width=0.5, fill="hair_hi")
    nose = polyline_shape("nariz", [(1, -141), (-1, -137)], close=False, stroke="skin_sh",
                          width=1.6, fill="none")
    blush = [ellipse_shape("rubor_l", -22, -136, 7, 3.2, stroke="clear", width=0.5,
                           fill="blush"),
             ellipse_shape("rubor_r", 22, -136, 7, 3.2, stroke="clear", width=0.5,
                           fill="blush")]
    return [Symbol("cuerpo", legs + [neck, dress, dress_sh, fold, collar]),
            Symbol("cabeza", [face, face_sh, nose]),
            Symbol("pelo_atras", [hair_back]), Symbol("flequillo", [fringe, hi]),
            eye_symbol("ojo_l", -14, "open"), eye_symbol("ojo_r", 14, "open"),
            Symbol("rubor", blush), mouth_symbol("rest"),
            arm_symbol(0.0), long_hair_symbol(0.0)]


# ---------- drawn replacement poses (frame by frame, like cels) --------------

def eye_symbol(name: str, cx: float, state: str) -> Symbol:
    """Blink is a drawing swap (open / half / closed), not a scale: the eye
    instance pivots on the neck for head tilt, so scaling would slide it."""
    cy = -150
    out = -1.0 if cx < 0 else 1.0       # outer corner side of this eye
    # upper lash hugs the eye top and drops toward the OUTER corner (soft, not a frown)
    lash = polyline_shape(f"{name}_pest", [(cx - 6 * out, cy - 8), (cx, cy - 10),
                                           (cx + 9 * out, cy - 5)],
                          close=False, stroke="ink", width=2.6, fill="none")
    if state == "open":
        return Symbol(name, [ellipse_shape(name, cx, cy, 6.5, 9, stroke="ink", width=1.0,
                                           fill="eye"),
                             ellipse_shape(f"{name}_b", cx + 2, cy - 4, 2.2, 2.6,
                                           stroke="clear", width=0.5, fill="eye_hi"),
                             lash])
    if state == "half":
        return Symbol(name, [ellipse_shape(name, cx, cy + 3, 6.5, 4.5, stroke="ink", width=1.0,
                                           fill="eye"),
                             polyline_shape(f"{name}_pest", [(cx - 8, cy - 1), (cx, cy - 3),
                                                             (cx + 8, cy - 1)],
                                            close=False, stroke="ink", width=2.4, fill="none")])
    if state == "closed":
        return Symbol(name, [polyline_shape(name, [(cx - 8, cy + 1), (cx, cy + 5),
                                                   (cx + 8, cy + 1)],
                                            close=False, stroke="ink", width=2.4, fill="none")])
    raise ValueError(f"unknown eye state {state!r}")


def mouth_symbol(state: str) -> Symbol:
    if state == "rest":
        return Symbol("boca", [polyline_shape("boca", [(-4, -126), (0, -123), (4, -126)],
                                              close=False, stroke="ink", width=1.4,
                                              fill="none")])
    if state == "smile":
        return Symbol("boca", [pose_shape("boca", [(-7, -128), (7, -128), (4, -121),
                                                    (0, -119), (-4, -121)], 3,
                                          stroke="ink", width=1.4, fill="dress_sh")])
    raise ValueError(f"unknown mouth state {state!r}")


BLINKS = (79, 220, 324)          # drawing index of each closed frame
SMILE = (0.33, 0.72)             # open smile while she waves


def eye_state(f: int) -> str:
    d = min(abs(f - b) for b in BLINKS)
    return "closed" if d == 0 else "half" if d == 1 else "open"


def arm_symbol(t: float) -> Symbol:
    """M1: in-between arm for shot time t (bone-space origin = shoulder)."""
    return Symbol("brazo", [pose_shape("brazo", rig.arm_loop_at(t), 4,
                                       stroke="ink", width=2.0, fill="skin")])


def long_hair_symbol(t: float) -> Symbol:
    """M1: flowing back hair for shot time t (origin = neck)."""
    return Symbol("pelo_largo", [pose_shape("pelo_largo", rig.hair_loop_at(t), 4,
                                            stroke="ink", width=2.2, fill="hair_sh")])


# ---------- tracks -----------------------------------------------------------

def linear_track(target, prop, pairs):
    return Track(target, prop, pairs)


def eased_track(target, prop, pts, names):
    """Expand coarse keys with an easing per segment into 13 keys per segment."""
    keys = []
    for (t0, v0), (t1, v1), nm in zip(pts, pts[1:], names):
        for k in range(13):
            u = k / 12
            t = t0 + (t1 - t0) * u
            keys.append((t, sample_keys([(t0, v0), (t1, v1)], t, [nm])))
    # each segment already ends with its own endpoint; drop duplicate times
    dedup = []
    for t, v in keys:
        if not dedup or t > dedup[-1][0]:
            dedup.append((t, v))
    return Track(target, prop, dedup)


def sway_keys(amp: float, phase: float, cycles: float, step: int = 36, base: float = 0.0):
    return [(k / step, base + amp * math.sin(2 * math.pi * cycles * k / step + phase))
            for k in range(step + 1)]


# ---------- build the shot ---------------------------------------------------

def build() -> Scene:
    sc = Scene(W, H, PAL["sky_top"], PAL, loop=False)  # one-shot shot, not a loop
    for sym in [sky_symbol(), sun_symbol(), cloud_symbol("nube"), petal_symbol(),
                range_symbol("sierra_lejos", "mtn_far", 330, 90, 3),
                range_symbol("sierra_cerca", "mtn_near", 380, 70, 9),
                hill_symbol(), tree_symbol("sakura", 4, TreeParams(
                    depth=5, trunk=95.0, decay=0.72, split=0.9, spread=(0.3, 0.7),
                    width=7.0, stroke="trunk", leaf="blossom", leaf_size=7.0))] + girl_symbols():
        sc.add_symbol(sym)

    # z: 0 static sky; sun/cloud far; mountains; tree and girl near
    sc.add_instance(Instance("cielo", "cielo", "fondo", z=0.0))
    sc.add_instance(Instance("sol", "sol", "cielo", z=0.0, tx=760, ty=150))
    sc.add_instance(Instance("nube1", "nube", "cielo", z=0.05, tx=180, ty=90, scale=0.9))
    sc.add_instance(Instance("nube2", "nube", "cielo", z=0.08, tx=640, ty=190, scale=0.7))
    sc.add_instance(Instance("lejos", "sierra_lejos", "montes", z=0.0, tx=0, ty=0))
    sc.add_instance(Instance("cerca", "sierra_cerca", "montes", z=0.0, tx=0, ty=0))
    sc.add_instance(Instance("colina", "colina", "suelo", z=0.0, tx=0, ty=0))
    sc.add_instance(Instance("arbol", "sakura", "primer_plano", z=0.7, pivot=(0, 0),
                             tx=700, ty=470, scale=0.9))
    # girl: body stays put, hair/fringe/arm/eyes move
    cx, cy = 360, 500
    # back-to-front order: hair behind, then body, head, fringe, face, arm in front
    neck, shoulder = (0, -120), (30, -104)
    sc.add_instance(Instance("pelo_largo", "pelo_largo", "personaje", z=0.9, pivot=(0, 0),
                             tx=cx + neck[0], ty=cy + neck[1]))
    for nm, sym, piv in [("pelo_atras", "pelo_atras", neck), ("cuerpo", "cuerpo", (0, 0)),
                         ("cabeza", "cabeza", neck), ("flequillo", "flequillo", neck),
                         ("rubor", "rubor", neck), ("ojo_l", "ojo_l", neck),
                         ("ojo_r", "ojo_r", neck), ("boca", "boca", neck)]:
        sc.add_instance(Instance(nm, sym, "personaje", z=0.9, pivot=piv, tx=cx, ty=cy))
    # the arm symbol is redrawn per drawing by the rig; its origin is the shoulder
    sc.add_instance(Instance("brazo", "brazo", "personaje", z=0.9, pivot=(0, 0),
                             tx=cx + shoulder[0], ty=cy + shoulder[1]))
    # extra: breathing scale on the body, head nod
    # petals: 10 seeded, falling and swaying
    rng = random.Random(21)
    for i in range(10):
        x0, y0 = rng.uniform(90, W - 90), rng.uniform(40, 200)
        nm = f"petalo{i}"
        sc.add_instance(Instance(nm, "petalo", "primer_plano", z=0.85, tx=x0, ty=y0,
                                 scale=0.8 + 0.4 * rng.random()))
        y1 = min(y0 + 160 + 200 * rng.random(), H - 40)
        sc.add_track(Track(nm, "ty", [(0.0, y0), (1.0, y1)]))
        amp = min(14 + 10 * rng.random(), x0 - 20, W - 20 - x0)  # tx tracks are absolute
        sc.add_track(Track(nm, "tx", sway_keys(amp, rng.random() * 6,
                                               2 + rng.randrange(3), base=x0)))
    # tracks: camera pan with ease in/out, clouds drift, sun breathes
    sc.add_track(eased_track("camera", "cam_x", [(0, 0), (1, 24)], ["ease_in_out_cubic"]))
    sc.add_track(Track("nube1", "tx", [(0, 180), (1, 300)]))
    sc.add_track(Track("nube2", "tx", [(0, 640), (1, 560)]))
    sc.add_track(Track("sol", "scale", sway_keys(0.04, 0.0, 1.0, 24, base=1.0)))
    # girl: hair sway, arm swing, breathing, blinks, head nod
    # the wave is the M1 rig (bone angle + shape morph), not a rot track any more.
    # head tilt about the neck (degrees): crown, face, fringe, eyes, mouth, blush
    tilt = [(0.0, 0.0), (0.18, 0.0), (0.26, 6.0), (0.50, 6.0), (0.58, -4.0),
            (0.78, -4.0), (0.86, 0.0), (1.0, 0.0)]
    for nm in ("pelo_atras", "cabeza", "flequillo", "ojo_l", "ojo_r", "boca", "rubor"):
        sc.add_track(Track(nm, "rot", tilt))
    sc.add_track(Track("cuerpo", "scale", sway_keys(0.012, 0.0, 2.0, 24, base=1.0)))
    return sc


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    out = Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    frames = int(argv[2]) if len(argv) > 2 else DRAWINGS
    first = int(argv[3]) if len(argv) > 3 else 0
    sc = build()
    for f in range(first, first + frames):
        (out / f"drawing_{f:03d}.isyvg").write_text(drawing(sc, f), encoding="utf-8")
    return 0


def drawing(sc: Scene, f: int) -> str:
    """Frame by frame: swap in this drawing's in-between silhouettes, then emit."""
    t = f / DRAWINGS
    sc.symbols["brazo"] = arm_symbol(t)
    sc.symbols["pelo_largo"] = long_hair_symbol(t)
    sc.symbols["ojo_l"] = eye_symbol("ojo_l", -14, eye_state(f))
    sc.symbols["ojo_r"] = eye_symbol("ojo_r", 14, eye_state(f))
    sc.symbols["boca"] = mouth_symbol("smile" if SMILE[0] <= t <= SMILE[1] else "rest")
    return sc.frame_program(f, DRAWINGS)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
