"""Frame clipping gates: default unchanged (core still refuses), cropping makes
out-of-frame shots legal, inside shapes byte-identical, open strokes split,
fully-outside shapes dropped, deterministic."""

from __future__ import annotations

import pytest

from isyvg import run
from isyvg.core import Deny
from isyvg.frame_clip import clip_polygon, clip_polyline, flatten
from isyvg.scene import Instance, Scene, Symbol, ellipse_shape, polyline_shape

PAL = {"clear": "#00000000", "ink": "#101010", "f": "#ff99cc"}


def _scene(clip: bool, cx: float, cy: float, r: float = 60.0) -> Scene:
    sc = Scene(200, 100, "#ffffff", PAL, clip=clip)
    sc.add_symbol(Symbol("o", [ellipse_shape("e", 0, 0, r, r, stroke="ink", width=2,
                                             fill="f")]))
    sc.add_instance(Instance("i", "o", "p", z=0.5, tx=cx, ty=cy))
    return sc


def test_default_still_fails_closed():
    with pytest.raises(Deny):
        run(_scene(False, 100, 90).frame_program(0, 1))


def test_clip_makes_cropped_shot_legal_and_inside():
    prog = _scene(True, 100, 90).frame_program(0, 1)
    run(prog)
    for line in prog.splitlines():
        if line.startswith(("MOVE", "LINE")):
            x, y = map(float, line.split()[1:3])
            assert 0 <= x <= 200 and 0 <= y <= 100


def test_inside_shapes_byte_identical():
    assert _scene(True, 100, 50, 30).frame_program(0, 1) == \
        _scene(False, 100, 50, 30).frame_program(0, 1)


def test_fully_outside_shape_dropped():
    prog = _scene(True, 100, 400, 30).frame_program(0, 1)
    assert "ID i_e" not in prog
    run(prog.replace("SAVE", "PEN up\nMOVE 1 1\nLINE 2 2\nSAVE"))


def test_open_stroke_splits_into_pieces():
    pieces = clip_polyline([(-10, 50), (50, 50), (50, 150), (150, 150), (150, 50),
                            (210, 50)], 200, 100)
    assert len(pieces) == 2
    assert pieces[0][0] == (0.0, 50.0) and pieces[1][-1] == (200.0, 50.0)


def test_polygon_clip_and_flatten_deterministic():
    pts = flatten((0, 0), [("CURVE", 300, 0, 300, 300, 0, 300), ("LINE", 0, 0)])
    a = clip_polygon(pts, 200, 100)
    assert a == clip_polygon(pts, 200, 100)
    assert all(0 <= x <= 200 and 0 <= y <= 100 for x, y in a) and len(a) >= 3


def test_open_shape_in_scene_split_ids_unique():
    sc = Scene(200, 100, "#ffffff", PAL, clip=True)
    sc.add_symbol(Symbol("l", [polyline_shape("s", [(-10, 50), (50, 50), (50, 150),
                                                    (150, 150), (150, 50), (210, 50)],
                                              close=False, stroke="ink", width=2,
                                              fill="none")]))
    sc.add_instance(Instance("i", "l", "p", z=0.5))
    prog = sc.frame_program(0, 1)
    ids = [ln for ln in prog.splitlines() if ln.startswith("ID ")]
    assert ids == ["ID i_s", "ID i_s_1"]
    run(prog)
