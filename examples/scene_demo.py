"""Scene v0 demo: one sakura tree symbol instanced at two depths, a cloud on a
loop, falling petals and a camera that drifts (parallax: near moves more).

    python3 examples/scene_demo.py OUT_DIR [FRAMES]    # default 24 frames
Writes OUT_DIR/frame_NN.isyvg; render each with `python3 -m isyvg.cli run`.
Only ISyVG text is produced; the engine draws it.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

from isyvg.scene import (Instance, Scene, Symbol, Track, ellipse_shape,
                         polyline_shape)

W, H = 640, 400
PALETTE = {
    "clear": "#00000000", "sky": "#2a1f5c", "trunk": "#4a2c2a",
    "blossom": "#ffb7d0", "blossom_dk": "#e8799e", "light": "#ffe0ec",
    "cloud": "#c08ad6", "petal": "#ffd1e3", "hill": "#2e2150", "hill2": "#4a3370",
}


def tree_symbol() -> Symbol:
    shapes = [polyline_shape("tronco", [(-8, 0), (-4, -60), (-6, -110), (6, -110), (4, -60), (8, 0)],
                             stroke="trunk", width=2, fill="trunk", close=True)]
    rng = random.Random(3)
    for k in range(40):
        ang = rng.uniform(0, math.tau)
        r = 70 * math.sqrt(rng.random())
        cx, cy = r * math.cos(ang), -130 + r * math.sin(ang) * 0.8
        rad = rng.uniform(7, 13)
        shapes.append(ellipse_shape(f"f{k}", cx, cy, rad, rad * 0.82, stroke="clear",
                                    width=0.5, fill=("blossom", "blossom_dk", "light")[k % 3]))
    return Symbol("sakura", shapes)


def cloud_symbol() -> Symbol:
    return Symbol("cloud", [ellipse_shape("c", 0, 0, 60, 14, stroke="clear", width=0.5,
                                          fill="cloud"),
                            ellipse_shape("c2", 14, -6, 34, 9, stroke="clear", width=0.5,
                                          fill="light")])


def hill_symbol(name: str, fill: str) -> Symbol:
    pts = [(0, 300), (160, 270), (320, 292), (480, 262), (640, 288), (640, 400), (0, 400)]
    return Symbol(name, [polyline_shape("cresta", pts, stroke="clear", width=0.5, fill=fill)])


def petal_symbol() -> Symbol:
    return Symbol("petal", [ellipse_shape("p", 0, 0, 4, 2.6, stroke="clear", width=0.5,
                                          fill="petal")])


def build(frames: int) -> Scene:
    sc = Scene(W, H, PALETTE["sky"], PALETTE)
    sc.add_symbol(tree_symbol())
    sc.add_symbol(cloud_symbol())
    sc.add_symbol(petal_symbol())
    sc.add_symbol(hill_symbol("colina", "hill2"))
    # ground ridge at depth 0 (does not move), far tree (0.2), two near trees (1.0)
    sc.add_instance(Instance("colina", "colina", "suelo", z=0.0))
    sc.add_instance(Instance("arbol_lejos", "sakura", "fondo", z=0.2, pivot=(0, 0),
                             tx=330, ty=275, scale=0.5))
    sc.add_instance(Instance("arbol_izq", "sakura", "primer_plano", z=1.0, pivot=(0, 0),
                             tx=110, ty=330, scale=1.1))
    sc.add_instance(Instance("arbol_der", "sakura", "primer_plano", z=1.0, pivot=(0, 0),
                             tx=530, ty=330, scale=1.0))
    # cloud drifting on a loop
    sc.add_instance(Instance("nube", "cloud", "cielo", z=0.1, tx=300, ty=90))
    sc.add_track(Track("nube", "tx", [(0, 300), (0.5, 340), (1, 300)]))
    # petals sway on a loop, depth 0.6
    rng = random.Random(11)
    for i in range(12):
        x0, y0 = rng.uniform(60, 580), rng.uniform(60, 300)
        sway = rng.uniform(4, 10)
        ph = rng.uniform(0, math.tau)
        sid = f"petalo_{i}"
        sc.add_instance(Instance(sid, "petal", "petalos", z=0.6, tx=x0, ty=y0))
        keys_x = [(k / 4, x0 + sway * math.sin(ph + math.tau * k / 4)) for k in range(5)]
        keys_x[-1] = (1.0, keys_x[0][1])  # close the loop exactly
        sc.add_track(Track(sid, "tx", keys_x))
    # camera drifts left-right: near layers move more than far ones
    sc.add_track(Track("camera", "cam_x", [(0, 0), (0.5, 30), (1, 0)]))
    return sc


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1
    out = Path(argv[0])
    frames = int(argv[1]) if len(argv) > 1 else 24
    out.mkdir(parents=True, exist_ok=True)
    scene = build(frames)
    for f in range(frames):
        (out / f"frame_{f:02d}.isyvg").write_text(scene.frame_program(f, frames), encoding="utf-8")
    print(f"wrote {frames} frames to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
