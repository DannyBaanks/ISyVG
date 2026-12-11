"""External gates G6 and G8. They need sibling checkouts and ImageMagick and
skip cleanly when those are missing:

- G6 raster parity with FLOW `flow paint` (Bresenham) -> needs FLOW repo.
- G8 FlowSight reads the rasterized SVG and finds each path where ISyVG's
  state says it is -> needs FlowSight repo.

Locations: env ISYVG_FLOW_REPO / ISYVG_FLOWSIGHT_REPO, default ../FLOW and
../FlowSight next to this repo. Rasterizer: ImageMagick `convert` with its
internal MSVG renderer and +antialias.

Measured fact (ImageMagick 6.9.12-98 MSVG): this renderer places pixel
centres on INTEGER coordinates (not .5 as the SVG spec assumes), so pixel
(x, y) of `flow paint` corresponds to ISyVG point (x, y). G6 encodes that
convention; another rasterizer may need a 0.5 offset.
"""

from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from isyvg import run, run_to_svg, state_dict

ROOT = Path(__file__).resolve().parent.parent
FLOW = Path(os.environ.get("ISYVG_FLOW_REPO", ROOT.parent / "FLOW"))
FLOWSIGHT = Path(os.environ.get("ISYVG_FLOWSIGHT_REPO", ROOT.parent / "FlowSight"))
CONVERT = shutil.which("convert")

Image = pytest.importorskip("PIL.Image")
needs_convert = pytest.mark.skipif(CONVERT is None, reason="ImageMagick convert not found")


def rasterize(svg: bytes, tmp: Path, name: str) -> Path:
    s, p = tmp / f"{name}.svg", tmp / f"{name}.png"
    s.write_bytes(svg)
    subprocess.run([CONVERT, "+antialias", f"MSVG:{s}", str(p)], check=True, capture_output=True)
    return p


def ink(img, w: int, h: int) -> set[tuple[int, int]]:
    img = img.convert("RGB")
    return {(x, y) for x in range(w) for y in range(h) if sum(img.getpixel((x, y))) < 384}


# ---------------------------------------------------------------- G6

LINES = {
    "horizontal": (2, 5, 40, 5),
    "vertical": (5, 2, 5, 40),
    "diag45": (2, 2, 40, 40),
    "anti45": (40, 2, 2, 40),
    "slope1_3": (2, 10, 44, 24),
    "slope2_1": (10, 2, 30, 42),
    "slope3_7": (3, 30, 38, 45),
}
EXACT = {"horizontal", "vertical", "diag45", "anti45"}


@needs_convert
@pytest.mark.skipif(not (FLOW / "flow" / "paint" / "painter.py").exists(), reason="FLOW repo not found")
@pytest.mark.parametrize("name", list(LINES))
def test_g6_raster_parity_with_flow_paint(name, tmp_path):
    sys.path.insert(0, str(FLOW))
    try:
        from flow.paint.painter import run_paint_program
    finally:
        sys.path.remove(str(FLOW))
    W = H = 48
    x0, y0, x1, y1 = LINES[name]
    fp = run_paint_program(
        f"CANVAS {W} {H}\nCOLOR bg 255 255 255\nRECT 0 0 {W} {H} bg\n"
        f"COLOR ink 0 0 0\nLINE {x0} {y0} {x1} {y1} ink\n"
    )
    bres = ink(Image.open(io.BytesIO(fp.png_bytes)), W, H)
    svg = run_to_svg(f"CANVAS {W} {H} #ffffff\nCAP square\nMOVE {x0} {y0}\nLINE {x1} {y1}\n")
    vec = ink(Image.open(rasterize(svg, tmp_path, name)), W, H)
    if name in EXACT:
        assert vec == bres, f"{name}: only_flow={len(bres - vec)} only_isyvg={len(vec - bres)}"
    else:
        # geometric 1px coverage is a superset of Bresenham; measured, not equal
        assert bres <= vec, f"{name}: Bresenham pixels missing: {sorted(bres - vec)[:5]}"
        assert len(vec) <= 2 * len(bres)


# ---------------------------------------------------------------- G8

G8_PROGRAM = """CANVAS 160 100 #ffffff
WIDTH 1
JOIN miter
COLOR r #ff0000
FILL r
MOVE 10 10
LINE 40 10
LINE 40 30
LINE 10 30
ID red_box
CLOSE
COLOR g #00ff00
FILL g
MOVE 60 20
LINE 110 20
LINE 110 70
LINE 60 70
ID green_box
CLOSE
COLOR b #0000ff
FILL b
MOVE 120 60
LINE 150 90
LINE 120 90
ID blue_tri
CLOSE
"""
BBOX_RE = re.compile(r"bbox=\[(\d+),(\d+),(\d+),(\d+)\)")


@needs_convert
@pytest.mark.skipif(not (FLOWSIGHT / "flowsight.py").exists(), reason="FlowSight repo not found")
def test_g8_flowsight_finds_each_path_where_state_says(tmp_path):
    st = run(G8_PROGRAM).state
    png = rasterize(run_to_svg(G8_PROGRAM), tmp_path, "g8")
    db = tmp_path / "g8.db"
    fs = [sys.executable, str(FLOWSIGHT / "flowsight.py")]
    subprocess.run(fs + ["index", str(png), str(db)], check=True, capture_output=True, cwd=FLOWSIGHT)
    for p in state_dict(st)["paths"]:
        out = subprocess.run(fs + ["find", str(db), p["stroke"]], check=True,
                             capture_output=True, text=True, cwd=FLOWSIGHT).stdout
        m = BBOX_RE.search(out)
        assert m, f"FlowSight did not find {p['id']} ({p['stroke']}): {out[:200]}"
        fx0, fy0, fx1, fy1 = map(int, m.groups())  # half-open [x0, x1)
        bx0, by0, bx1, by1 = map(float, p["control_bbox"])
        half = float(p["width"]) / 2
        # seen pixels lie inside the control bbox grown by half the stroke
        assert fx0 >= bx0 - half - 1 and fy0 >= by0 - half - 1
        assert fx1 - 1 <= bx1 + half + 1 and fy1 - 1 <= by1 + half + 1
        # and cover it: IoU of the boxes >= 0.9
        ix = max(0, min(fx1, bx1 + 1) - max(fx0, bx0))
        iy = max(0, min(fy1, by1 + 1) - max(fy0, by0))
        inter = ix * iy
        union = (fx1 - fx0) * (fy1 - fy0) + (bx1 + 1 - bx0) * (by1 + 1 - by0) - inter
        assert inter / union >= 0.9, f"{p['id']}: IoU {inter / union:.3f}"
