import copy
import subprocess
import sys
from math import hypot, isfinite

import pytest

import plate
from checks import emitted, visible
from control import ROOT, raster, sha
from nib import envelope


@pytest.mark.parametrize(
    "p",
    [
        [(0, 0), (0, 0), (7, 2), (8, 2)],
        [(0, 0), (10, 0), (0, 10), (0, 0)],
        [(0, 0), (12, 0), (0, 0.00002), (-1, 0)],
        [(1, 1), (4, 2), (1, 1)],
    ],
)
def test_nib(p):
    profile = (0.1, 3, 1, 0.1)
    hull = envelope(p, profile)
    assert hull == envelope(p, profile)
    assert all(isfinite(x + y) for x, y in hull)
    n = len(hull) // 2
    for (x, y), (a, b) in zip(hull[:n], hull[::-1]):
        assert hypot(x - a, y - b) <= 3.00001
    if p[0] == p[-1]:
        assert hull[0] == hull[n - 1]
    with pytest.raises(ValueError):
        envelope([(0, 0), (0, 0)], profile)


def test_limit(tmp_path):
    import isyvg.core

    assert isyvg.core.MAX_OPS == 20000
    valid = "CANVAS 10 10\n" + "PEN up\n" * 19999
    assert isyvg.run_to_svg(valid)
    bad = valid + "PEN up\n"
    target = tmp_path / "must-not-exist.svg"
    r = subprocess.run(
        [sys.executable, "-m", "isyvg.cli", "run", "-", "-o", str(target)],
        cwd=ROOT,
        input=bad.encode(),
        capture_output=True,
    )
    assert r.returncode == 2 and not target.exists() and not r.stdout
    assert b"DENY TOO_MANY_OPS" in r.stderr
    print(r.stderr.decode().strip(), "no output")


def test_negative():
    code, s = plate.draw(253, fx=False)
    svg, img = raster.paint(code, 253)
    emitted(svg, s.marks)
    visible(svg, s.marks)
    assert s.marks["fur-digit1"]["visibility"] == "visible"
    mutated = copy.deepcopy(s.marks)
    x, y = mutated["fur-digit1"]["xy"]
    mutated["fur-digit1"]["xy"] = (x + 4, y)
    with pytest.raises(ValueError, match="fur-digit1 geometry mismatch"):
        emitted(svg, mutated)
    wrong = img.copy()
    wrong[320, 600, 0] ^= 1
    assert sha(img) != sha(wrong)
    print("4px fur displacement and one flipped BGR bit detected")
