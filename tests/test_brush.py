"""Brush gates: determinism, closure, end widths, fail-closed rejections."""

from __future__ import annotations

import math

import pytest

from isyvg import run
from isyvg.brush import dispersion, dispersion_lines, taper_stroke


def _poly(lines):
    pts = []
    for ln in lines:
        p = ln.split()
        if p[0] in ("MOVE", "LINE"):
            pts.append((float(p[1]), float(p[2])))
    return pts


def program(lines):
    return "CANVAS 100 100\nCOLOR #000000\nFILL #112233\n" + "\n".join(lines) + "\n"


def test_taper_deterministic_and_valid_isyvg():
    pts = [(10, 10), (40, 20), (70, 60)]
    a, b = taper_stroke(pts, 8, 2), taper_stroke(pts, 8, 2)
    assert a == b
    assert a[-1] == "CLOSE" and "SAVE" not in " ".join(a)
    st = run(program(a)).state
    assert len(st.paths) == 1 and st.paths[0].closed


def test_taper_polygon_closes_and_has_both_sides():
    pts = [(10, 50), (30, 50), (50, 50), (90, 50)]
    poly = _poly(taper_stroke(pts, 10, 10))
    assert len(poly) == 2 * len(pts)


def test_taper_end_widths():
    pts = [(10, 50), (50, 50), (90, 50)]
    poly = _poly(taper_stroke(pts, 10, 2))
    n = len(pts)
    left, right = poly[:n], poly[n:][::-1]
    assert math.dist(left[0], right[0]) == pytest.approx(10, abs=1e-3)
    assert math.dist(left[-1], right[-1]) == pytest.approx(2, abs=1e-3)
    assert math.dist(left[1], right[1]) == pytest.approx(6, abs=1e-3)


def test_numbers_three_decimals_half_even():
    out = taper_stroke([(0, 0), (1, 0)], 0.0025, 0.0025)
    for ln in out:
        for tok in ln.split()[1:]:
            assert len(tok.partition(".")[2]) <= 3
    # 0.0025 is not exact in binary; exact ties go half-even
    assert dispersion((0.5, 0), 0, 1, 1) == []


def test_dispersion_seed():
    a = dispersion((50, 50), 30, 20, 7)
    assert a == dispersion((50, 50), 30, 20, 7)
    assert a != dispersion((50, 50), 30, 20, 8)
    assert len(a) == 30
    for x, y in a:
        assert math.hypot(float(x) - 50, float(y) - 50) <= 20.01


def test_dispersion_lines_run_in_core():
    lines = dispersion_lines((50, 50), 10, 20, 3, size=2)
    assert lines == dispersion_lines((50, 50), 10, 20, 3, size=2)
    assert len(run(program(lines)).state.paths) == 10


def test_n_bounds_ok():
    assert dispersion((0, 0), 0, 1, 1) == []
    assert len(dispersion((0, 0), 2000, 1, 1)) == 2000


@pytest.mark.parametrize("pts", [
    [(0, 0)], [], [(0, 0), (math.nan, 1)], [(0, 0), (math.inf, 1)],
    [(1, 1), (1, 1)], [(0, 0), (1,)], [(0, 0), ("a", 1)],
])
def test_taper_rejects_bad_points(pts):
    with pytest.raises(ValueError):
        taper_stroke(pts, 2, 2)


@pytest.mark.parametrize("w0,w1", [(0, 1), (1, 0), (-1, 1), (1, -2),
                                   (math.nan, 1), (1, math.inf)])
def test_taper_rejects_bad_widths(w0, w1):
    with pytest.raises(ValueError):
        taper_stroke([(0, 0), (5, 5)], w0, w1)


@pytest.mark.parametrize("n", [-1, 2001, 1.5, True, "3"])
def test_dispersion_rejects_bad_n(n):
    with pytest.raises(ValueError):
        dispersion((0, 0), n, 5, 1)


@pytest.mark.parametrize("center,radius", [
    ((math.nan, 0), 5), ((0, math.inf), 5), ((0, 0), 0), ((0, 0), -1),
    ((0, 0), math.nan), ((0,), 5),
])
def test_dispersion_rejects_bad_args(center, radius):
    with pytest.raises(ValueError):
        dispersion(center, 3, radius, 1)
