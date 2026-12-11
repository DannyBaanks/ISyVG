"""ISyVG v0.1 gates G1-G5, G7 (see README). Run: python3 -m pytest -q"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from isyvg import Deny, run, run_to_svg, state_dict
from isyvg.adapters.flow_trace import trace_to_isyvg
from isyvg.cli import main

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "tests" / "golden"
FIX = ROOT / "tests" / "fixtures"
SVG_NS = "{http://www.w3.org/2000/svg}"


def svg_of(src: str) -> str:
    return run_to_svg(src).decode()


# ---------------------------------------------------------------- G1 determinism


def test_g1_same_program_same_bytes_in_process():
    src = (ROOT / "examples" / "casa.isyvg").read_text()
    assert run_to_svg(src) == run_to_svg(src)


def test_g1_same_bytes_across_processes(tmp_path):
    prog = ROOT / "examples" / "casa.isyvg"
    digests = set()
    for i in range(2):
        out = tmp_path / f"o{i}.svg"
        subprocess.run([sys.executable, "-m", "isyvg.cli", "run", str(prog), "-o", str(out)],
                       check=True, cwd=ROOT, capture_output=True)
        digests.add(hashlib.sha256(out.read_bytes()).hexdigest())
    assert len(digests) == 1


def test_g1_numbers_round_to_thousandths_half_even():
    s = svg_of("CANVAS 10 10\nMOVE 1.0005 1.0015\nLINE 2.12349 3")
    assert 'd="M 1 1.002 L 2.123 3"' in s


# ---------------------------------------------------------------- G2 DENY matrix

DENY_CASES = [
    ("", "NO_CANVAS"),
    ("MOVE 1 1", "NO_CANVAS"),
    ("CANVAS 10 10\nCANVAS 10 10", "SECOND_CANVAS"),
    ("CANVAS 0 10", "BAD_RANGE"),
    ("CANVAS 8193 10", "BAD_RANGE"),
    ("CANVAS 10.5 10", "BAD_RANGE"),
    ("CANVAS 10 10\nLINE 11 0", "OUT_OF_CANVAS"),
    ("CANVAS 10 10\nLINE -1 0", "OUT_OF_CANVAS"),
    ("CANVAS 10 10\nMOVE 0 10.001", "OUT_OF_CANVAS"),
    ("CANVAS 10 10\nQUAD 20 5 5 5", "OUT_OF_CANVAS"),  # control point
    ("CANVAS 10 10\nCURVE 1 1 1 -2 5 5", "OUT_OF_CANVAS"),
    ("CANVAS 10 10\nLINE nan 1", "BAD_NUMBER"),
    ("CANVAS 10 10\nLINE inf 1", "BAD_NUMBER"),
    ("CANVAS 10 10\nLINE 1e2 1", "BAD_NUMBER"),
    ("CANVAS 10 10\nLINE 1", "BAD_ARITY"),
    ("CANVAS 10 10\nCURVE 1 1 1 1 1", "BAD_ARITY"),
    ("CANVAS 10 10\nPAINT 1 1", "UNKNOWN_OP"),
    ("CANVAS 10 10\nCOLOR nope", "UNKNOWN_COLOR"),
    ("CANVAS 10 10\nCOLOR a #12345", "BAD_COLOR"),
    ("CANVAS 10 10\nCOLOR 9a #123456", "BAD_NAME"),
    ("CANVAS 10 10\nWIDTH 0", "BAD_RANGE"),
    ("CANVAS 10 10\nWIDTH 11", "BAD_RANGE"),
    ("CANVAS 10 10\nPEN sideways", "BAD_ARGS"),
    ("CANVAS 10 10\nCAP pointy", "BAD_ARGS"),
    ("CANVAS 10 10\nCLOSE", "NO_PATH"),
    ("CANVAS 10 10\nLINE 1 1\nID a\nPEN up\nLINE 2 2\nID a", "DUP_ID"),
    ("CANVAS 10 10\nLINE 1 1\nID a\nID b", "ID_ALREADY_SET"),
    ("CANVAS 10 10\nID p3", "RESERVED_ID"),
    ("CANVAS 10 10\nID layer-x", "RESERVED_ID"),
    ("CANVAS 10 10\nID lonely", "UNUSED_ID"),
    ("CANVAS 10 10\nUNDO", "UNDO_EMPTY"),
    ("CANVAS 10 10\nLINE 1 1\nUNDO 2", "UNDO_EMPTY"),
    ("CANVAS 10 10\nUNDO 0", "BAD_NUMBER"),
    ("CANVAS 10 10\nREDO", "REDO_EMPTY"),
    ("CANVAS 10 10\nLINE 1 1\nUNDO\nLINE 2 2\nREDO", "REDO_EMPTY"),
    ("CANVAS 10 10\nSAVE out.png", "BAD_ARGS"),
    ("CANVAS 10 10\nLINE 1 1 " + "x" * 5000, "LINE_TOO_LONG"),
]


@pytest.mark.parametrize("src,code", DENY_CASES)
def test_g2_deny_matrix(src, code):
    with pytest.raises(Deny) as e:
        run_to_svg(src)
    assert e.value.code == code
    assert str(e.value).startswith(f"DENY {code} line ")


def test_g2_deny_emits_nothing(tmp_path):
    prog = tmp_path / "bad.isyvg"
    prog.write_text("CANVAS 10 10\nLINE 1 1\nLINE 99 1\nSAVE out.svg\n")
    out = tmp_path / "x.svg"
    rc = main(["run", str(prog), "-o", str(out)])
    assert rc == 2
    assert not out.exists() and not (tmp_path / "out.svg").exists()


def test_g2_deny_reports_line_number():
    with pytest.raises(Deny) as e:
        run("CANVAS 10 10\n# comment\n\nLINE 99 1")
    assert e.value.line == 4


# ---------------------------------------------------------------- G3 undo / redo

BODY = "CANVAS 50 50\nCOLOR ink #112233\nMOVE 5 5\nLINE 20 20\nQUAD 30 5 40 20\nID wave"


def test_g3_undo_redo_is_identity():
    assert svg_of(BODY + "\nLINE 45 45\nUNDO\nREDO") == svg_of(BODY + "\nLINE 45 45")


def test_g3_undo_restores_previous():
    assert svg_of(BODY + "\nLINE 45 45\nUNDO") == svg_of(BODY)


def test_g3_undo_everything_is_empty_canvas():
    assert svg_of("CANVAS 50 50\nLINE 1 1\nLINE 2 2\nUNDO 2") == svg_of("CANVAS 50 50")


def test_g3_undo_restores_cursor_and_style():
    st = run(BODY + "\nCOLOR #ff0000\nMOVE 49 49\nUNDO 2").state
    assert st.cursor[0] == 40 and st.stroke == "#112233"


def test_g3_new_op_clears_redo():
    with pytest.raises(Deny) as e:
        run(BODY + "\nUNDO\nMOVE 1 1\nREDO")
    assert e.value.code == "REDO_EMPTY"


# ---------------------------------------------------------------- semantics


def test_pen_down_move_draws_pen_up_move_relocates():
    st = run("CANVAS 20 20\nMOVE 1 1\nPEN down\nMOVE 5 1\nMOVE 5 5\nPEN up\nMOVE 9 9").state
    assert len(st.paths) == 1 and len(st.paths[0].segments) == 2
    assert st.cursor == (9, 9) and st.current is None


def test_style_change_mid_stroke_starts_new_path():
    st = run("CANVAS 20 20\nLINE 5 5\nCOLOR #00ff00\nLINE 9 9").state
    assert [p.stroke for p in st.paths] == ["#000000", "#00ff00"]
    assert st.paths[1].start == (5, 5)


def test_close_returns_cursor_to_start():
    st = run("CANVAS 20 20\nMOVE 2 2\nLINE 8 2\nLINE 8 8\nCLOSE").state
    assert st.paths[0].closed and st.cursor == (2, 2)


def test_pending_id_names_next_path():
    st = run("CANVAS 20 20\nID roof\nLINE 3 3").state
    assert st.paths[0].id == "roof"


def test_inline_comment_and_hex_color_not_comment():
    st = run("CANVAS 20 20\nCOLOR a #a0b0c0  # pick ink\nLINE 3 3 # draw").state
    assert st.paths[0].stroke == "#a0b0c0"


def test_alpha_becomes_opacity():
    s = svg_of("CANVAS 20 20\nCOLOR #ff000080\nLINE 3 3")
    assert 'stroke="#ff0000" stroke-opacity="0.502"' in s


def test_state_dict_reports_cursor_and_bbox():
    d = state_dict(run("CANVAS 20 20\nMOVE 1 2\nQUAD 10 0 15 9\nID q").state)
    assert d["schema"] == "isyvg.state.v1"
    assert d["cursor"] == ["15", "9"]
    assert d["paths"][0]["control_bbox"] == ["1", "0", "15", "9"]


# ---------------------------------------------------------------- G4 golden


def test_g4_golden_casa():
    src = (ROOT / "examples" / "casa.isyvg").read_text()
    assert run_to_svg(src) == (GOLDEN / "casa.svg").read_bytes()


def test_g4_golden_inline_minimal():
    assert svg_of("CANVAS 4 3\nLINE 4 3") == (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<svg xmlns="http://www.w3.org/2000/svg" width="4" height="3" viewBox="0 0 4 3">\n'
        '<g id="layer-base">\n'
        '<path id="p1" d="M 0 0 L 4 3" fill="none" stroke="#000000" stroke-width="1" '
        'stroke-linecap="round" stroke-linejoin="round"/>\n'
        "</g>\n</svg>\n"
    )


# ---------------------------------------------------------------- G5 valid SVG


@pytest.mark.parametrize("prog", sorted((ROOT / "examples").glob("*.isyvg")))
def test_g5_valid_svg(prog):
    st = run(prog.read_text()).state
    root = ET.fromstring(run_to_svg(prog.read_text()))
    assert root.tag == SVG_NS + "svg"
    assert root.get("viewBox") == f"0 0 {st.width} {st.height}"
    ids = [el.get("id") for el in root.iter() if el.get("id")]
    assert len(ids) == len(set(ids))


# ---------------------------------------------------------------- G7 FLOW adapter


def test_g7_flow_trace_adapter_counts():
    trace = json.loads((FIX / "vortex.trace.json").read_text())
    events = trace["events"]
    n_particles = sum(e["type"] == "PARTICLE_SPAWN" for e in events)
    n_moves = sum(e["type"] == "PARTICLE_MOVE" for e in events)
    st = run(trace_to_isyvg(trace, scale=8)).state
    assert st.width == st.height == 64 * 8
    assert len(st.paths) == n_particles == 8
    assert sum(len(p.segments) for p in st.paths) == n_moves == 40
    assert sorted(p.id for p in st.paths) == sorted(f"particle-{i}" for i in range(8))


def test_g7_adapter_is_deterministic():
    trace = json.loads((FIX / "vortex.trace.json").read_text())
    assert trace_to_isyvg(trace) == trace_to_isyvg(trace)


def test_g7_adapter_rejects_non_flow():
    with pytest.raises(ValueError):
        trace_to_isyvg({"metadata": {"engine": "OTHER"}})


def test_g7_out_of_canvas_points_split_the_path():
    trace = {
        "metadata": {"engine": "FLOW", "engine_version": "flow-0.1+trace-1",
                     "config": {"image_size": [4, 4]}},
        "events": [
            {"tick": 0, "pid": 0, "type": "PARTICLE_SPAWN", "payload": {"x": 1, "y": 1}},
            {"tick": 0, "pid": 0, "type": "PARTICLE_MOVE", "payload": {"x_to": 2, "y_to": 1}},
            {"tick": 1, "pid": 0, "type": "PARTICLE_MOVE", "payload": {"x_to": 9, "y_to": 1}},
            {"tick": 2, "pid": 0, "type": "PARTICLE_MOVE", "payload": {"x_to": 3, "y_to": 2}},
            {"tick": 3, "pid": 0, "type": "PARTICLE_MOVE", "payload": {"x_to": 3, "y_to": 3}},
        ],
    }
    text = trace_to_isyvg(trace, scale=1)
    st = run(text).state
    assert [p.id for p in st.paths] == ["particle-0", "p2"]
    assert "out_of_canvas_points_skipped=1" in text
