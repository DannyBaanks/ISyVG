"""Gates for isyvg.depth (convex occlusion)."""

import pytest

from isyvg.depth import area, visible_fragments

SQ = [(0, 0), (4, 0), (4, 4), (0, 4)]


def sq(x, y, s):
    return [(x, y), (x + s, y), (x + s, y + s), (x, y + s)]


def vis_area(frags):
    return sum(abs(area(f)) for f in frags)


def test_fully_hidden_polygon_is_empty():
    r = visible_fragments([("back", 0, sq(1, 1, 2)), ("front", 1, SQ)])
    assert r["back"] == []
    assert vis_area(r["front"]) == pytest.approx(16, abs=1e-6)


def test_partial_occlusion_area():
    r = visible_fragments([("a", 0, SQ), ("b", 1, sq(2, 2, 4))])
    assert vis_area(r["a"]) == pytest.approx(16 - 4, abs=1e-6)
    assert vis_area(r["b"]) == pytest.approx(16, abs=1e-6)


def test_hole_in_middle_area():
    r = visible_fragments([("a", 0, sq(0, 0, 10)), ("b", 1, sq(3, 3, 4))])
    assert vis_area(r["a"]) == pytest.approx(100 - 16, abs=1e-6)


def test_two_overlapping_occluders_no_double_count():
    r = visible_fragments([("a", 0, sq(0, 0, 10)), ("b", 1, sq(0, 0, 5)), ("c", 2, sq(3, 0, 5))])
    # union of b and c = 8x5 = 40 minus nothing hidden by c over b: b visible = 3*5
    assert vis_area(r["a"]) == pytest.approx(100 - 40, abs=1e-6)
    assert vis_area(r["b"]) == pytest.approx(15, abs=1e-6)


def test_triangle_occluder():
    tri = [(0, 0), (4, 0), (0, 4)]
    r = visible_fragments([("a", 0, SQ), ("t", 1, tri)])
    assert vis_area(r["a"]) == pytest.approx(8, abs=1e-6)


def test_order_stable_and_input_order_independent():
    a = [("b", 1, sq(0, 0, 3)), ("a", 1, sq(1, 1, 3)), ("c", 0, sq(0, 0, 5))]
    r1 = visible_fragments(a)
    r2 = visible_fragments(list(reversed(a)))
    assert list(r1) == ["c", "a", "b"] == list(r2)
    assert r1 == r2
    assert visible_fragments(a) == r1


def test_equal_z_resolved_by_id():
    r = visible_fragments([("a", 0, SQ), ("b", 0, SQ)])
    assert r["a"] == [] and vis_area(r["b"]) == pytest.approx(16)


def test_winding_independent():
    r = visible_fragments([("a", 0, SQ[::-1]), ("b", 1, sq(2, 2, 4))])
    assert vis_area(r["a"]) == pytest.approx(12, abs=1e-6)


def test_rounding_three_decimals_half_even():
    tri = [(0, 0), (1, 0), (0, 1)]
    r = visible_fragments([("t", 0, [(0.0005, 0), (1, 0), (0, 1)]), ("u", 1, [(5, 5), (6, 5), (5, 6)])])
    assert r["t"][0][0] == (0.0, 0.0)  # 0.0005 -> 0.000 (half-even)
    r = visible_fragments([("t", 0, [(0.0015, 0), (1, 0), (0, 1)])])
    assert r["t"][0][0] == (0.002, 0.0)
    assert tri


def test_concave_rejected():
    with pytest.raises(ValueError, match="convex"):
        visible_fragments([("c", 0, [(0, 0), (4, 0), (4, 4), (2, 1), (0, 4)])])


@pytest.mark.parametrize(
    "polys",
    [
        [("a", 0, [(0, 0), (1, 1)])],
        [("a", 0, [(0, 0), (float("nan"), 0), (0, 1)])],
        [("a", 0, [(0, 0), (float("inf"), 0), (0, 1)])],
        [("a", float("nan"), SQ)],
        [("a", float("inf"), SQ)],
        [("a", 0, SQ), ("a", 1, SQ)],
        [("a", 0, [(0, 0), (1, 1), (2, 2)])],
        [("a", 0, [(0, 0), "xy", (0, 1)])],
        ["bad"],
    ],
)
def test_rejections(polys):
    with pytest.raises(ValueError):
        visible_fragments(polys)
