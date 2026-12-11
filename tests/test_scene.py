"""Scene v0 gates: M1 instances/transforms, M2 timeline/determinism, M3 depth.

Nothing here touches the core format: every frame is plain ISyVG text that
must also pass the core (`isyvg.run`). Gates that need external tools are
not used here; these run anywhere with Python 3.10+.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from isyvg import run
from isyvg.scene import (Instance, Scene, SceneError, Shape, Symbol, Track,
                         _sample, _xf, ellipse_shape, polyline_shape)

ROOT = Path(__file__).resolve().parents[1]
PAL = {"clear": "#00000000", "ink": "#222222", "sky": "#101030"}


DEMO = ROOT / "examples" / "scene_demo.py"


def load_demo():
    import importlib.util
    spec = importlib.util.spec_from_file_location("scene_demo", DEMO)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def base_scene() -> Scene:
    sc = Scene(200, 200, PAL["sky"], PAL)
    sc.add_symbol(Symbol("dot", [Shape("d", (10, 20), [("LINE", 30, 20), ("LINE", 30, 40)],
                                       stroke="ink", width=1.0, fill="none", close=False)]))
    return sc


def moves(text: str) -> dict[str, tuple[float, float]]:
    """Map ID -> first MOVE point, read from the emitted program."""
    out, cur_move = {}, None
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        if ln.startswith("MOVE "):
            cur_move = tuple(float(v) for v in ln.split()[1:3])
        if ln.startswith("ID "):
            out[ln.split()[1]] = cur_move
    return out


# ------------------------------------------------------------- M1
def test_m1_identity_instance_keeps_local_coordinates():
    sc = base_scene()
    sc.add_instance(Instance("a", "dot", "capa"))
    m = moves(sc.frame_program(0, 1))
    assert m["a_d"] == (10.0, 20.0)


def test_m1_two_instances_are_independent_translations():
    sc = base_scene()
    sc.add_instance(Instance("a", "dot", "capa", tx=0))
    sc.add_instance(Instance("b", "dot", "capa", tx=100))
    m = moves(sc.frame_program(0, 1))
    assert m["b_d"][0] - m["a_d"][0] == pytest.approx(100.0)
    assert m["a_d"] == (10.0, 20.0)  # editing b did not move a


def test_m1_rotation_and_scale_about_pivot():
    inst = Instance("r", "dot", "capa", pivot=(50, 50), rot=90)
    x, y = _xf(60, 50, inst, 90.0, 1.0, 0.0, 0.0)
    assert (round(x, 6), round(y, 6)) == (50.0, 60.0)
    x, y = _xf(60, 50, inst, 0.0, 2.0, 0.0, 0.0)
    assert (round(x, 6), round(y, 6)) == (70.0, 50.0)


@pytest.mark.parametrize("build, code", [
    (lambda sc: sc.add_instance(Instance("a", "nope", "c")), "MISSING_SYMBOL"),
    (lambda sc: (sc.add_instance(Instance("a", "dot", "c")),
                 sc.add_instance(Instance("a", "dot", "c"))), "DUP_INSTANCE"),
    (lambda sc: sc.add_instance(Instance("a", "dot", "c", z=1.5)), "BAD_DEPTH"),
    (lambda sc: sc.add_instance(Instance("a", "dot", "c", tx=float("nan"))), "NON_FINITE"),
    (lambda sc: sc.add_instance(Instance("a", "dot", "c", scale=0)), "BAD_SCALE"),
    (lambda sc: sc.add_track(Track("ghost", "tx", [(0, 0)])), "UNKNOWN_TARGET"),
    (lambda sc: (sc.add_instance(Instance("a", "dot", "c")),
                 sc.add_track(Track("a", "cam_x", [(0, 0)]))), "BAD_TRACK_TARGET"),
    (lambda sc: (sc.add_instance(Instance("a", "dot", "c")),
                 sc.add_track(Track("a", "tx", [(0, 0), (0.5, 5), (1, 3)]))),
     "LOOP_DISCONTINUOUS"),
    (lambda sc: (sc.add_instance(Instance("a", "dot", "c")),
                 sc.add_track(Track("a", "tx", [(0.5, 0), (0.2, 1)]))), "BAD_KEYS"),
])
def test_m1_rejections_fail_closed(build, code):
    sc = base_scene()
    with pytest.raises(SceneError) as e:
        build(sc)
        sc.frame_program(0, 2)
    assert e.value.code == code


def test_m1_instance_budget():
    from isyvg.scene import MAX_INSTANCES
    sc = base_scene()
    for i in range(MAX_INSTANCES):
        sc.add_instance(Instance(f"i{i}", "dot", "c"))
    with pytest.raises(SceneError) as e:
        sc.add_instance(Instance("extra", "dot", "c"))
    assert e.value.code == "BUDGET_INSTANCES"


def test_m1_every_frame_passes_the_core():
    sc = base_scene()
    sc.add_instance(Instance("a", "dot", "capa", tx=5))
    sc.add_track(Track("a", "tx", [(0, 5), (0.5, 40), (1, 5)]))
    for f in range(8):
        result = run(sc.frame_program(f, 8))  # raises Deny if the core refuses
        assert result is not None


# ------------------------------------------------------------- M2
def test_m2_linear_interpolation_and_endpoints():
    keys = [(0.0, 0.0), (0.5, 10.0), (1.0, 0.0)]
    assert _sample(keys, 0.0) == 0.0
    assert _sample(keys, 0.25) == pytest.approx(5.0)
    assert _sample(keys, 0.5) == pytest.approx(10.0)
    assert _sample(keys, 0.75) == pytest.approx(5.0)


def test_m2_loop_continuity_last_to_first_step_is_like_any_other():
    """Loop check: the step from the last frame to frame 0 is as small as the
    others (the scene is periodic), not just equal at N=0."""
    sc = base_scene()
    sc.add_instance(Instance("a", "dot", "capa"))
    sc.add_track(Track("a", "tx", [(0, 0), (0.25, 20), (0.5, 0), (0.75, -20), (1, 0)]))
    n = 24
    vals = [sc.value("a", "tx", f / n, 0.0) for f in range(n)]
    steps = [abs(vals[(f + 1) % n] - vals[f]) for f in range(n)]
    # the wrap step (last -> first) is no bigger than the steps inside the loop
    assert steps[n - 1] <= max(steps[:-1]) + 1e-9


def test_m2_same_scene_same_bytes_across_processes():
    code = (
        "import importlib.util as u, sys;"
        "s = u.spec_from_file_location('d', sys.argv[1]); m = u.module_from_spec(s);"
        "s.loader.exec_module(m);"
        "sys.stdout.write(m.build(24).frame_program(5, 24))"
    )
    a = subprocess.run([sys.executable, "-c", code, str(DEMO)], capture_output=True,
                       text=True, check=True, env={"PYTHONHASHSEED": "1", "PATH": ""}).stdout
    b = subprocess.run([sys.executable, "-c", code, str(DEMO)], capture_output=True,
                       text=True, check=True, env={"PYTHONHASHSEED": "999", "PATH": ""}).stdout
    assert hashlib.sha256(a.encode()).hexdigest() == hashlib.sha256(b.encode()).hexdigest()


def test_m2_bad_frame_index_is_refused():
    sc = base_scene()
    sc.add_instance(Instance("a", "dot", "capa"))
    with pytest.raises(SceneError) as e:
        sc.frame_program(24, 24)
    assert e.value.code == "BAD_FRAME"


# ------------------------------------------------------------- M3
def test_m3_parallax_near_moves_more_than_far():
    sc = base_scene()
    sc.add_instance(Instance("far", "dot", "fondo", z=0.2, tx=0))
    sc.add_instance(Instance("near", "dot", "frente", z=1.0, tx=0))
    sc.add_track(Track("camera", "cam_x", [(0, 0), (0.5, 30), (1, 0)]))
    m0 = moves(sc.frame_program(0, 2))
    m1 = moves(sc.frame_program(1, 2))  # t = 0.5, camera at 30
    shift_far = m1["far_d"][0] - m0["far_d"][0]
    shift_near = m1["near_d"][0] - m0["near_d"][0]
    assert shift_far == pytest.approx(6.0)
    assert shift_near == pytest.approx(30.0)
    assert shift_near / shift_far == pytest.approx(5.0)


def test_m3_far_is_drawn_first_and_order_is_stable():
    sc = base_scene()
    sc.add_instance(Instance("near", "dot", "frente", z=1.0))
    sc.add_instance(Instance("far", "dot", "fondo", z=0.2))
    text = sc.frame_program(0, 1)
    assert text.index("LAYER fondo") < text.index("LAYER frente")
    assert text == sc.frame_program(0, 1)


def test_m3_geometry_of_source_symbol_is_unchanged():
    """Depth never edits the symbol: building frames must not mutate it."""
    sc = base_scene()
    sc.add_instance(Instance("a", "dot", "capa", z=0.7, tx=3))
    before = list(sc.symbols["dot"].shapes[0].segs)
    sc.frame_program(3, 8)
    assert sc.symbols["dot"].shapes[0].segs == before


def test_m3_demo_scene_all_frames_pass_core():
    sc = load_demo().build(12)
    for f in range(12):
        run(sc.frame_program(f, 12))


def test_ellipse_and_polyline_helpers_produce_closed_shapes():
    e = ellipse_shape("e", 0, 0, 5, 3, stroke="ink", width=1, fill="none")
    assert len(e.segs) == 4 and e.close
    p = polyline_shape("p", [(0, 0), (4, 0), (0, 3)])
    assert p.segs == [("LINE", 4, 0), ("LINE", 0, 3)]
