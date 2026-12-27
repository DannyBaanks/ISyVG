"""Baseline gate and preselected witnesses. No code in aisle19 is edited."""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / "experiments" / "aisle19"
sys.path[:0] = [str(ROOT), str(A)]
import isyvg
import movie
import raster
import cast as cast, pen as pen

FRAMES = range(240, 264)
# In surface coordinates, before perspective, curl and camera.
MARKS = {
    **{f"fur-digit{i}": (17, -8) for i in range(4)},
    **{f"keratin-{i}": (-13, -4) for i in range(4)},
    **{
        f"wear-{side}-{i}": (x, y)
        for side in ("lower", "upper")
        for i, (x, y) in enumerate(((57, 26), (99, 21)))
    },
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def baseline():
    buf = (A / "evidence/frames.json").read_bytes()
    if sha(buf) != "951d29698cb017e326a2e238e7e65b8a221b87d809d9630d30715c9b0d39fa65":
        raise RuntimeError("base manifest changed")
    return json.loads(buf)


def check():
    ref = baseline()
    print(len(ref), sum(r[4] for r in ref), max(r[4] for r in ref))
    for f in FRAMES:
        code = movie.frame(f)
        svg, bgr = raster.paint(code, f)
        n = len(isyvg.parse_program(code))
        if [f, sha(code.encode()), sha(svg), sha(bgr), code.count("\n")] != ref[f]:
            raise ValueError(f"baseline mismatch at {f}")
        print(f, n, "ops", len(svg), "bytes OK")
    print("witnesses", MARKS)


if __name__ == "__main__":
    check()
