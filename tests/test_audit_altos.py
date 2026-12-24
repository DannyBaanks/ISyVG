"""Regression tests for the high findings of the 2026-12-24 audit.

Each case reproduced a crash or an injection before the fix: SAVE path
traversal, op injection through scene/flow_trace/grammar, crashes outside
the DENY contract, unhashable scene values, and scene geometry that
interpenetrated or walked off the table.
"""

from __future__ import annotations

import pytest

from isyvg import Deny, run
from isyvg.adapters.flow_trace import trace_to_isyvg
from isyvg.brush import taper_stroke
from isyvg.cli import main
from isyvg.grammar import GrammarError, TreeParams, tree_symbol
from isyvg.sampler import SamplerError, sample
from isyvg.scene import Instance, Scene, SceneError, Shape, Symbol

INJECT = "\nSAVE ../../x.svg"


# ---------------------------------------------------------------- SAVE
@pytest.mark.parametrize("name", ["../../x.svg", "../x.svg", "/tmp/x.svg", "sub/x.svg",
                                  "sub\\x.svg", "..svg", ".hidden.svg", "a..svg", "x.svg/.."])
def test_save_rejects_folders(name):
    with pytest.raises(Deny):
        run(f"CANVAS 10 10\nSAVE {name}")


@pytest.mark.parametrize("name", ["casa.svg", "mi-dibujo_1.svg", "a.b.svg", "X.SVG"])
def test_save_plain_name_still_works(name):
    assert run(f"CANVAS 10 10\nSAVE {name}").save == name


def test_cli_save_symlink_escape_is_refused(tmp_path):
    outside = tmp_path / "outside.svg"
    outside.write_text("keep me")
    prog_dir = tmp_path / "prog"
    prog_dir.mkdir()
    (prog_dir / "link.svg").symlink_to(outside)
    prog = prog_dir / "p.isyvg"
    prog.write_text("CANVAS 10 10\nSAVE link.svg\n")
    assert main(["run", str(prog)]) == 1
    assert outside.read_text() == "keep me"


def test_cli_explicit_output_anywhere_still_works(tmp_path):
    prog = tmp_path / "p.isyvg"
    prog.write_text("CANVAS 10 10\nSAVE casa.svg\n")
    out = tmp_path / "elsewhere" / "o.svg"
    out.parent.mkdir()
    assert main(["run", str(prog), "-o", str(out)]) == 0
    assert b"<svg" in out.read_bytes()
    assert main(["run", str(prog)]) == 0
    assert b"<svg" in (tmp_path / "casa.svg").read_bytes()


# ---------------------------------------------------------------- crashes -> DENY
@pytest.mark.parametrize("src", [
    "CANVAS 10 10\nMOVE " + "9" * 100 + " 1",
    "CANVAS 10 10\nWIDTH " + "9" * 100,
    "CANVAS 10 10\nUNDO \u00b2",
    "CANVAS \u00b2 10",
    "CANVAS 10 10\nREDO \u0661\u0662",
])
def test_core_bad_numbers_deny_not_crash(src):
    with pytest.raises(Deny):
        run(src)


def test_fmt_rounding_is_half_even_regardless_of_context():
    from decimal import Decimal, getcontext
    from isyvg.core import fmt
    ctx = getcontext()
    old = ctx.rounding
    try:
        ctx.rounding = "ROUND_UP"
        assert fmt(Decimal("1.0005")) == "1"
        assert fmt(Decimal("1.0015")) == "1.002"
    finally:
        ctx.rounding = old


# ---------------------------------------------------------------- scene injection
def _scene(**kw):
    sc = Scene(kw.get("w", 100), 100, kw.get("bg", "#ffffff"), kw.get("pal", {"ink": "#000000"}))
    sc.add_symbol(Symbol("a", [Shape(kw.get("sid", "s1"), (0, 0),
                                    [(kw.get("kind", "LINE"), 10, 10)],
                                    stroke=kw.get("stroke", "ink"), width=kw.get("width", 1.0),
                                    fill=kw.get("fill", "none"), close=False)]))
    sc.add_instance(Instance(kw.get("iid", "i1"), "a", kw.get("layer", "base")))
    return sc


@pytest.mark.parametrize("kw", [
    {"bg": "#ffffff" + INJECT}, {"bg": "red"}, {"pal": {"ink" + INJECT: "#000000"}},
    {"pal": {"ink": "#000" + INJECT}}, {"layer": "base" + INJECT},
    {"stroke": "ink" + INJECT}, {"fill": "ink" + INJECT}, {"iid": "i" + INJECT},
    {"sid": "s" + INJECT}, {"kind": "LINE" + INJECT}, {"kind": "SAVE"},
    {"width": float("nan")}, {"width": float("inf")}, {"width": 1e30},
    {"width": "1" + INJECT}, {"width": 0}, {"width": -1}, {"w": 100.5}, {"w": True},
])
def test_scene_rejects_injection_and_bad_numbers(kw):
    with pytest.raises(SceneError):
        _scene(**kw).frame_program(0, 1)


def test_scene_good_frame_still_emits():
    assert "SAVE scene.svg" in _scene().frame_program(0, 1)


# ---------------------------------------------------------------- flow_trace
def _trace(**meta):
    m = {"engine": "FLOW", "engine_version": "flow-0.1+trace-1", "seed": 7,
         "program_sha256": "ab12", "config": {"image_size": [10, 10]}}
    m.update(meta)
    return {"metadata": m, "events": [
        {"type": "PARTICLE_SPAWN", "pid": 1, "payload": {"x": 1, "y": 1}},
        {"type": "PARTICLE_MOVE", "pid": 1, "tick": 1, "payload": {"x_to": 2, "y_to": 2}}]}


def test_flow_good_trace_converts_and_runs():
    run(trace_to_isyvg(_trace()))


@pytest.mark.parametrize("trace,kw", [
    (_trace(seed="1" + INJECT), {}),
    (_trace(program_sha256="ab" + INJECT), {}),
    (_trace(config={"image_size": ["10", 10]}), {}),
    (_trace(config={"image_size": [10**9, 10]}), {}),
    (_trace(config=None), {}),
    ({"metadata": {"engine": "FLOW", "engine_version": "flow-0.1+trace-1"}}, {}),
    ("not a trace", {}),
    (_trace(), {"width": "1" + INJECT}),
    (_trace(), {"width": "0"}),
    (_trace(), {"scale": True}),
    (_trace(), {"scale": 10**9}),
])
def test_flow_malformed_is_value_error_not_crash(trace, kw):
    with pytest.raises(ValueError):
        trace_to_isyvg(trace, **kw)


@pytest.mark.parametrize("events", [
    [{"type": "PARTICLE_SPAWN", "pid": "1" + INJECT, "payload": {"x": 1, "y": 1}}],
    [{"type": "PARTICLE_SPAWN", "pid": 1, "payload": {"x": float("nan"), "y": 1}}],
    [{"type": "PARTICLE_SPAWN", "pid": 1}],
    [{"type": "PARTICLE_MOVE", "pid": 9, "tick": 1, "payload": {"x_to": 1, "y_to": 1}}],
    [{"type": "PARTICLE_SPAWN", "pid": 1, "payload": {"x": 1, "y": 1}}] * 2,
    ["junk"],
])
def test_flow_bad_events_are_value_error(events):
    trace = _trace()
    trace["events"] = events
    with pytest.raises(ValueError):
        trace_to_isyvg(trace)


# ---------------------------------------------------------------- grammar/sampler/brush
def test_grammar_rejects_injection_and_huge():
    with pytest.raises(GrammarError):
        tree_symbol("t", 1, TreeParams(stroke="x" + INJECT))
    with pytest.raises(GrammarError):
        tree_symbol("t", 1, TreeParams(leaf="x" + INJECT))
    with pytest.raises(GrammarError):
        tree_symbol("t", 1, TreeParams(trunk=10**400))


def test_sampler_and_brush_huge_ints_are_clean_errors():
    with pytest.raises(SamplerError):
        sample({"x": ("float", 0, 10**400)}, 2, 1)
    with pytest.raises(ValueError):
        taper_stroke([(0, 0), (1, 1)], 10**400, 1)
    with pytest.raises(ValueError):
        taper_stroke([(0, 0), (float("nan"), 1)], 1, 1)


# ---------------------------------------------------------------- escenas
np = pytest.importorskip("numpy")
pytest.importorskip("PIL")
from isyvg.escenas import Rechazo, resolver  # noqa: E402


@pytest.mark.parametrize("raw", [
    {"lugar": [], "cosas": [{"pieza": "taza"}]},
    {"cosas": [{"pieza": []}]},
    {"cosas": [{"pieza": "taza", "material": {}, "color": "azul"}]},
    {"cosas": [{"pieza": "taza", "material": [], "color": "#112233"}]},
    {"cosas": [{"pieza": "taza", "color": []}]},
    {"foco": [], "cosas": [{"pieza": "taza"}]},
    {"cosas": [{"pieza": "libro"}, {"pieza": "taza", "sobre": []}]},
    {"cosas": [{"pieza": "libro"}, {"pieza": "taza", "junto_a": "libro", "lado": []}]},
    {"cosas": [{"pieza": "taza", "alto_cm": 10**400}]},
    {"cosas": [{"pieza": "taza", "giro": 10**400}]},
    {"cosas": [{"pieza": "taza", "en_cm": [10**400, 0]}]},
])
def test_escenas_unhashable_and_huge_deny_not_crash(raw):
    with pytest.raises(Rechazo):
        resolver(raw)


def test_escenas_sobre_does_not_interpenetrate_neighbour():
    raw = {"cosas": [{"pieza": "libro", "id": "libro", "alto_cm": 1},
                     {"pieza": "caja", "id": "caja", "alto_cm": 40,
                      "junto_a": "libro", "separacion_cm": 0},
                     {"pieza": "cuenco", "alto_cm": 13, "sobre": "libro"}]}
    with pytest.raises(Rechazo) as e:
        resolver(raw)
    assert "ENCIMADAS" in str(e.value)


def test_escenas_junto_a_chain_stays_on_table():
    cosas = [{"pieza": "libro", "id": "a"}]
    cosas += [{"pieza": "libro", "id": chr(98 + i), "junto_a": chr(97 + i),
               "separacion_cm": 30} for i in range(6)]
    with pytest.raises(Rechazo) as e:
        resolver({"cosas": cosas})
    assert "mesa" in str(e.value)


def test_escenas_normal_sobre_and_junto_a_still_work():
    plano = resolver({"cosas": [{"pieza": "libro", "id": "libro"},
                                 {"pieza": "taza", "sobre": "libro"},
                                 {"pieza": "naranja", "junto_a": "libro"}]})
    assert [c.id for c in plano.cosas] == ["libro", "taza", "naranja"]
