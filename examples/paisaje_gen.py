"""Writes examples/paisaje.isyvg: a sunset landscape with sakura trees,
mountains, a lake with reflections, falling petals and an anime girl
sitting on the shore. Only ISyVG ops; the engine does all the drawing.

    python3 examples/paisaje_gen.py
    python3 -m isyvg.cli run examples/paisaje.isyvg -o paisaje.svg
"""

from __future__ import annotations

import math
import os
import random
from pathlib import Path

# Animation: ISYVG_FRAMES=N ISYVG_FRAME=i writes frame i of an N-frame loop
# (examples/frames/). Unset, the output is the still picture, unchanged.
FRAMES = int(os.environ.get("ISYVG_FRAMES") or 0)
FRAME = int(os.environ.get("ISYVG_FRAME") or 0)
T = FRAME / FRAMES if FRAMES else 0.0  # 0..1 over one loop
PHASE = math.tau * T
SW = 1 if FRAMES else 0  # motion switch: 0 keeps the still identical

K = 0.5523  # cubic Bezier circle constant
W, H = 640, 400
HORIZON = 250  # y of the waterline
out: list[str] = []


def op(*parts) -> None:
    out.append(" ".join(str(p) for p in parts))


def n(v: float) -> str:
    return f"{v:.3f}".rstrip("0").rstrip(".")


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def ellipse(cx, cy, rx, ry, pid=None) -> None:
    kx, ky = rx * K, ry * K
    op("PEN up")
    op("MOVE", n(cx + rx), n(cy))
    if pid:
        op("ID", pid)
    op("CURVE", n(cx + rx), n(cy + ky), n(cx + kx), n(cy + ry), n(cx), n(cy + ry))
    op("CURVE", n(cx - kx), n(cy + ry), n(cx - rx), n(cy + ky), n(cx - rx), n(cy))
    op("CURVE", n(cx - rx), n(cy - ky), n(cx - kx), n(cy - ry), n(cx), n(cy - ry))
    op("CURVE", n(cx + kx), n(cy - ry), n(cx + rx), n(cy - ky), n(cx + rx), n(cy))
    op("CLOSE")


def shape(pid, start, *segs, close=True) -> None:
    op("PEN up")
    op("MOVE", *map(n, start))
    op("ID", pid)
    for kind, *pts in segs:
        op(kind, *map(n, pts))
    if close:
        op("CLOSE")
    else:
        op("PEN up")


def style(stroke, width, fill="none", cap="round", join="round") -> None:
    # A transparent stroke is drawn in the fill colour instead: the same
    # look, but rasterizers that ignore stroke-opacity (ImageMagick's MSVG)
    # would otherwise paint it black.
    if stroke == "clear" and fill != "none":
        stroke = fill
    op("COLOR", stroke)
    op("WIDTH", width)
    op("FILL", fill)
    op("CAP", cap)
    op("JOIN", join)


def poly(pid, pts, fill, stroke="clear", width=1.0) -> None:
    """Closed polygon through pts (straight edges)."""
    style(stroke, width, fill, join="round")
    shape(pid, pts[0], *(("LINE", x, y) for x, y in pts[1:]))


def mountain(pid, base_y, peaks, fill) -> None:
    """Ridge line from left to right, then closed down to base_y."""
    pts = [(0, base_y)] + peaks + [(W, base_y)]
    poly(pid, pts, fill)


def petal_shape(pid, x, y, size, ang, color) -> None:
    """A small petal: a teardrop rotated by ang (radians)."""
    style(color, 0.6, color)
    c, s = math.cos(ang), math.sin(ang)

    def p(dx, dy):
        return (x + dx * c - dy * s, y + dx * s + dy * c)

    a, b = p(-size, 0), p(size, 0)
    t1, t2 = p(-size * 0.2, -size * 0.9), p(size * 0.4, size * 0.6)
    shape(pid, a, ("CURVE", *t1, *p(size * 0.6, -size * 0.6), *b),
          ("CURVE", *p(size * 0.5, size * 0.6), *t2, *a))


def blossom_cloud(prefix, cx, cy, spread, count, rng, palette) -> None:
    for i in range(count):
        ang = rng.uniform(0, math.tau)
        r = spread * math.sqrt(rng.random())
        x = cx + r * math.cos(ang)
        y = cy + r * math.sin(ang) * 0.8
        rad = rng.uniform(7, 15)
        x = clamp(x, rad + 1, W - rad - 1)  # blossoms stay on the canvas
        y = clamp(y, rad + 1, HORIZON + 30)
        style("clear", 0.5, palette[i % len(palette)])
        ellipse(x, y, rad, rad * 0.82, f"{prefix}_{i}")


# ------------------------------------------------------------------ canvas
op("# Atardecer con sakura -- generado por examples/paisaje_gen.py")
op(f"CANVAS {W} {H} #1d1630")

for name, hexv in [
    ("sky_top", "#2a1f5c"), ("sky_mid", "#7b3f8f"), ("sky_low", "#f0766b"),
    ("sky_glow", "#ffb67a"), ("sun", "#fff2c2"), ("halo_out", "#b9587d"), ("halo_mid", "#e4786a"), ("halo_in", "#ffab5e"),
    ("far_mtn", "#6a4a8c"), ("mid_mtn", "#4a3370"), ("near_mtn", "#2e2150"),
    ("snow", "#f4e8ff"), ("tree_pink", "#ffb7d0"), ("tree_pink_dk", "#e8799e"),
    ("tree_light", "#ffe0ec"), ("trunk", "#4a2c2a"), ("trunk_lt", "#7a4a40"),
    ("grass", "#2a2a4a"), ("water_top", "#3b3f7a"), ("water_low", "#1a1c3c"),
    ("refl", "#ffb980"), ("ink", "#2a1f3d"), ("hair", "#2b2647"),
    ("hair_lit", "#4d4482"), ("skin", "#ffe3d3"), ("skin_sh", "#f2b9a5"),
    ("shirt", "#f7f7fb"), ("navy", "#26305e"), ("red", "#d8344f"),
    ("iris", "#7a5cf0"), ("pupil", "#1b1240"), ("white", "#ffffff"),
    ("petal", "#ffd1e3"), ("petal_dk", "#ff9ec0"), ("lantern", "#ffc857"),
    ("cloud", "#c08ad6"), ("cloud_lt", "#f3c4e0"), ("clear", "#00000000"),
]:
    op("COLOR", name, hexv)

rng = random.Random(20261211)

# ----------------------------------------------------------- sky bands
op("LAYER cielo")
bands = [(0, "sky_top"), (90, "sky_mid"), (160, "sky_low"), (215, "sky_glow")]
for i, (y0, col) in enumerate(bands):
    y1 = bands[i + 1][0] if i + 1 < len(bands) else HORIZON + 40
    poly(f"banda_{i}", [(0, y0), (W, y0), (W, y1), (0, y1)], col)

# sun glow (translucent halos) and sun disc

# soft clouds
op("LAYER nubes")
for i, (cx, cy, rx) in enumerate([(120, 120, 70), (300, 90, 90), (560, 150, 60), (60, 205, 50)]):
    cx = clamp(cx + SW * 12 * math.sin(PHASE + i), rx + 2, W - rx - 2)  # drift, stay on canvas
    style("clear", 0.5, "cloud")
    ellipse(cx, cy, rx, rx * 0.22, f"nube_{i}")
    style("clear", 0.5, "cloud_lt")
    ellipse(cx + rx * 0.2, cy - rx * 0.06, rx * 0.6, rx * 0.14, f"nube_lt_{i}")

# ----------------------------------------------------------- mountains
op("LAYER montanas")
far_peaks = [(0, 175), (60, 130), (110, 160), (170, 112), (230, 158), (300, 120),
             (360, 150), (420, 104), (480, 150), (540, 118), (600, 160), (W, 140)]
mountain("montana_lejana", 250, far_peaks, "far_mtn")
# snow caps on the tallest far peaks
for i, (x, y) in enumerate([(170, 112), (420, 104)]):
    poly(f"nieve_{i}", [(x - 22, y + 20), (x, y), (x + 22, y + 20), (x + 10, y + 16),
                        (x, y + 22), (x - 9, y + 15)], "snow")

# sun sets behind the far ridge: glow halos and disc drawn before the mid ridge
op("LAYER sol")
for i, (rr, col) in enumerate(((120, "halo_out"), (84, "halo_mid"), (56, "halo_in"))):
    style("clear", 0.5, col)
    pulse = 1 + SW * 0.04 * math.sin(PHASE)
    ellipse(430, 236, rr * pulse, rr * 0.9 * pulse, f"halo_{i}")
style("sun", 0.5, "sun")
ellipse(430, 236, 34, 33, "sol")

mid_peaks = [(0, 210), (80, 170), (150, 205), (220, 175), (290, 212), (360, 190),
             (430, 220), (500, 180), (570, 205), (W, 190)]
mountain("montana_media", 255, mid_peaks, "mid_mtn")

near_peaks = [(0, 232), (40, 214), (100, 240), (190, 226), (250, 244), (330, 230),
              (410, 246), (500, 226), (560, 238), (W, 228)]
mountain("montana_cercana", 262, near_peaks, "near_mtn")

# ------------------------------------------------------------- lake
op("LAYER lago")
poly("agua", [(0, HORIZON), (W, HORIZON), (W, H), (0, H)], "water_top")
poly("agua_fondo", [(0, 320), (W, 320), (W, H), (0, H)], "water_low")
# reflection of the sun: translucent horizontal strokes of decreasing width
op("LAYER reflejo")
for i in range(9):
    y = HORIZON + 10 + i * 9
    half = 60 - i * 5
    style("refl", 2.2 - i * 0.12, "none", cap="round")
    shape(f"reflejo_{i}", (430 - half, y), ("LINE", 430 + half * 0.6, y), close=False)
for i in range(16):
    y = HORIZON + 6 + i * 6
    x0 = rng.uniform(40, 560) + SW * 6 * math.sin(PHASE + i * 0.5)
    style("#e7b08a", 1.0, "none", cap="round")
    shape(f"ondulo_{i}", (x0, y), ("LINE", x0 + rng.uniform(14, 40), y), close=False)

# mountain reflections in the lake (mirrored, faded)
op("LAYER reflejo_monte")
mirror = [(x, 2 * HORIZON - y + 20) for x, y in near_peaks]
poly("reflejo_cerca", [(0, HORIZON + 4)] + mirror + [(W, HORIZON + 4)],
     "#241a44")

# ------------------------------------------------------- sakura trees
def tree(prefix, base_x, base_y, height, lean):
    """Trunk plus canopy of blossom clusters."""
    top_x, top_y = base_x + lean, base_y - height
    style("trunk", 6, "trunk")
    shape(f"{prefix}_tronco", (base_x - 8, base_y),
          ("QUAD", base_x - 4, base_y - height * 0.5, top_x - 6, top_y),
          ("LINE", top_x + 6, top_y),
          ("QUAD", base_x + 4, base_y - height * 0.5, base_x + 8, base_y))
    # branches
    for j, (dx, dy) in enumerate([(-50, -40), (45, -55), (-20, -90), (30, -100)]):
        style("trunk", 3, "none")
        bx, by = top_x + dx * 0.55 + lean * 0.2, top_y + dy * 0.45
        shape(f"{prefix}_rama_{j}", (top_x * 0.5 + base_x * 0.5, top_y + height * 0.4),
              ("QUAD", top_x + dx * 0.2, top_y + dy * 0.2, bx, by), close=False)
    # canopy clusters
    for k, (ox, oy, sp, cnt) in enumerate([
            (0, -10, 58, 48), (-45, 10, 36, 26), (42, 8, 36, 26),
            (-10, -55, 40, 28), (30, -48, 34, 22)]):
        blossom_cloud(f"{prefix}_flor_{k}", top_x + ox, top_y + oy, sp, cnt, rng,
                      ["tree_pink", "tree_pink_dk", "tree_light", "tree_pink"])


op("LAYER arboles_lejanos")
for i, x in enumerate((90, 150, 520, 575)):
    tree(f"lejano_{i}", x, 262, 120 - i * 6, (-8 if i % 2 else 10))

op("LAYER arboles")
tree("sakura_izq", 70, 300, 190, -12)
tree("sakura_der", 580, 300, 170, 14)

# ground at the shore (left) with grass ticks
op("LAYER orilla")
poly("orilla", [(0, 300), (120, 290), (250, 296), (360, 292), (520, 300), (W, 288),
                (W, H), (0, H)], "grass")
style("#3d3a66", 1.2, cap="round")
for i in range(14):
    x = rng.uniform(4, W - 4)
    y = rng.uniform(310, 352)
    shape(f"hierba_{i}", (x, y), ("QUAD", x + 2, y - 6, x + rng.uniform(-4, 4), y - rng.uniform(8, 14)), close=False)

# -------------------------------------------------------- character
# Girl sitting on the shore, facing the lake (x 300..360 region, bottom-right).
op("LAYER chica")
cx, top = 470, 196
# back hair falls behind the shoulders
style("ink", 2.2, "hair")
shape("pelo_atras", (cx - 34, top + 24),
      ("CURVE", cx - 46, top + 60, cx - 44, top + 110, cx - 50, top + 150),
      ("QUAD", cx, top + 160, cx + 50, top + 150),
      ("CURVE", cx + 44, top + 110, cx + 46, top + 60, cx + 34, top + 24))
# shirt
style("ink", 2, "shirt")
shape("camisa", (cx - 30, top + 96),
      ("CURVE", cx - 36, top + 128, cx - 40, top + 150, cx - 46, top + 168),
      ("LINE", cx + 46, top + 168),
      ("CURVE", cx + 40, top + 150, cx + 36, top + 128, cx + 30, top + 96),
      ("QUAD", cx, top + 112, cx - 30, top + 96))
style("ink", 1.6, "navy", join="miter")
shape("cuello", (cx - 12, top + 96), ("LINE", cx, top + 118), ("LINE", cx + 12, top + 96))
# neck and face
style("ink", 2, "skin")
shape("cara", (cx - 28, top + 40),
      ("CURVE", cx - 32, top + 62, cx - 20, top + 86, cx, top + 88),
      ("CURVE", cx + 20, top + 86, cx + 32, top + 62, cx + 28, top + 40),
      ("CURVE", cx + 26, top + 14, cx - 26, top + 14, cx - 28, top + 40))
style("clear", 0.5, "skin_sh")
shape("sombra_cuello", (cx - 8, top + 92), ("LINE", cx + 8, top + 92), ("LINE", cx + 8, top + 104),
      ("LINE", cx - 8, top + 104))
# eyes: closed, happy arcs with lashes
style("ink", 1.8, cap="round")
for side in (-1, 1):
    ex = cx + side * 11
    shape(f"ojo_{side}", (ex - 6, top + 52), ("QUAD", ex, top + 46, ex + 6, top + 52), close=False)
    shape(f"pestana_{side}", (ex + side * 6, top + 49), ("LINE", ex + side * 9, top + 44), close=False)
style("#c8475f", 1.6, cap="round")
shape("boca", (cx - 4, top + 70), ("QUAD", cx, top + 74, cx + 4, top + 70), close=False)
style("clear", 0.5, "#ff7f9f")
for side in (-1, 1):
    ellipse(cx + side * 18, top + 64, 6, 3.5, f"rubor_{side}")
# bangs and hair cap
style("ink", 2.2, "hair")
shape("flequillo", (cx - 30, top + 40),
      ("CURVE", cx - 34, top + 14, cx + 34, top + 14, cx + 30, top + 40),
      ("QUAD", cx + 22, top + 26, cx + 8, top + 34),
      ("QUAD", cx, top + 22, cx - 8, top + 34),
      ("QUAD", cx - 22, top + 26, cx - 30, top + 40))
style("hair_lit", 1.4, cap="round")
shape("brillo_pelo", (cx - 14, top + 20), ("QUAD", cx, top + 12, cx + 14, top + 20), close=False)
# sakura hair clip
style("ink", 1.2, "petal_dk")
petal_shape("clip_flor", cx + 22, top + 22, 5, 0.4, "petal_dk")

# lantern beside her
op("LAYER farol")
style("ink", 1.4, "lantern")
flick = 1 + SW * 0.08 * math.sin(3 * PHASE)
ellipse(cx + 96, top + 120, 12 * flick, 15 * flick, "farol")
style("ink", 1.2, "trunk")
shape("farol_asa", (cx + 96, top + 105), ("LINE", cx + 96, top + 95), close=False)

# ------------------------------------------------------- petals
op("LAYER petalos")
rng_motion = random.Random(7)  # separate stream: the still stays the same
for i in range(46):
    x = rng.uniform(20, W - 20)
    y = rng.uniform(40, H - 40)
    size = rng.uniform(2.6, 4.6)
    col = rng.choice(["petal", "petal_dk", "tree_light"])
    # motion: each petal falls 1 or 2 full cycles per loop and sways
    cycles = rng_motion.choice([1, 2])
    sway = rng_motion.uniform(3, 8)
    ph = rng_motion.uniform(0, math.tau)
    span = H - 80
    y = 40 + (y - 40 + T * cycles * span) % span
    x = x + SW * sway * math.sin(PHASE + ph)
    petal_shape(f"petalo_{i}", x, y, size, rng.uniform(0, math.tau), col)

# ------------------------------------------------------- finishing
op("LAYER brillo")
style("#f4f0ff", 1.4, cap="round")
for i, (x, y) in enumerate([(40, 60), (600, 40), (530, 370), (180, 360)]):
    shape(f"chispa_{i}", (x - 6, y), ("LINE", x + 6, y), close=False)
    shape(f"chispa_v_{i}", (x, y - 6), ("LINE", x, y + 6), close=False)

op("SAVE paisaje.svg")

if FRAMES:
    frames_dir = Path(__file__).with_name("frames")
    frames_dir.mkdir(exist_ok=True)
    target = frames_dir / f"frame_{FRAME:02d}.isyvg"
else:
    target = Path(__file__).with_name("paisaje.isyvg")
target.write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"wrote paisaje.isyvg ({len(out)} lines)")
