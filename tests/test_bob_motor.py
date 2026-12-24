"""Bob first, Blender second: translator, selection, fallback, real Bob."""

import json
import os
import stat

import pytest

pytest.importorskip("numpy")
pytest.importorskip("PIL")

from isyvg.escenas import bob, cycles, foto, resolver  # noqa: E402
from isyvg.escenas.cycles import MotorError  # noqa: E402

BIEN = {"escena": "cafe", "cosas": [{"pieza": "taza", "material": "ceramica", "contenido": "cafe"},
                                   {"pieza": "vela"}]}


@pytest.fixture
def libro(tmp_path, monkeypatch):
    monkeypatch.setenv("ISYVG_FALLOS", str(tmp_path / "fallos"))
    monkeypatch.delenv("ISYVG_MOTOR", raising=False)
    return tmp_path


# ------------------------------------------------------------- translator
def test_pipe_carries_calibrations(tmp_path):
    plano = resolver({"luz": "dorada", "cosas": [{"pieza": "esfera", "material": "oro"},
                                                  {"pieza": "vaso", "material": "vidrio", "contenido": "agua"}]})
    pipe, duenos = bob.traducir(plano, tmp_path, exposure=0.5)
    text = pipe.read_text()
    assert "aperture=" in text and "fstop" not in text
    apertura = float(text.split("aperture=")[1].split(",")[0])
    assert apertura == pytest.approx(plano.lente / plano.apertura / 1000, abs=1e-5)
    assert 'world(color=(0.55,0.64,0.95), strength=0.06)' in text  # golden recipe
    assert 'mat("gold"' in text and 'mat("glass"' in text and 'mat("water"' in text
    assert "seed=19" in text and "exposure=0.5" in text
    assert set(duenos.values()) == {c.id for c in plano.cosas}
    assert all((tmp_path / f"{n}.obj").is_file() for n in duenos)


def test_encontrar_honours_env(tmp_path, monkeypatch):
    monkeypatch.setenv("ISYVG_BOB", str(tmp_path / "nada"))
    assert bob.encontrar() is None
    fake = tmp_path / "bob"
    fake.write_text("#!/bin/sh\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("ISYVG_BOB", str(fake))
    assert bob.encontrar() == str(fake)


# ------------------------------------------------------- selection/fallback
def _png(path):
    from PIL import Image
    Image.new("RGB", (640, 400), (120, 110, 100)).save(path)
    return path


def _fake_engines(monkeypatch, bob_ok=True, bob_fails=False):
    calls = []

    def fake_bob(plano, salida, calidad, hilos=None):
        calls.append("bob")
        if bob_fails:
            raise MotorError("BOB_FALLO", "salida 3: boom")
        _png(salida)
        return {"motor": "bob", "tamano": (640, 400), "muestras": 48, "visibilidad": {}}

    def fake_cycles(plano, salida, calidad, hilos=None):
        calls.append("blender")
        _png(salida)
        return {"tamano": (640, 400), "muestras": 48}

    monkeypatch.setattr(bob, "encontrar", lambda: "/bin/bob" if bob_ok else None)
    monkeypatch.setattr(bob, "tirar", fake_bob)
    monkeypatch.setattr(cycles, "tirar", fake_cycles)
    return calls


def test_auto_paints_with_bob_first(libro, monkeypatch):
    calls = _fake_engines(monkeypatch)
    r = foto(BIEN, libro / "x.png", "rapida")
    assert calls == ["bob"] and r.motor["motor"] == "bob"
    assert not [a for a in r.avisos if a.codigo == "MOTOR"]


def test_auto_without_bob_falls_back_and_says_so(libro, monkeypatch):
    calls = _fake_engines(monkeypatch, bob_ok=False)
    r = foto(BIEN, libro / "x.png", "rapida")
    assert calls == ["blender"] and r.motor["motor"] == "blender"
    [aviso] = [a for a in r.avisos if a.codigo == "MOTOR"]
    assert aviso.huella == "MOTOR:sin_bob" and "ISYVG_BOB" in aviso.dice
    from isyvg.escenas import fallos
    assert [*fallos.crudo()][-1]["motor"]["motor"] == "blender"  # notebook knows


def test_auto_bob_failure_falls_back_and_says_so(libro, monkeypatch):
    calls = _fake_engines(monkeypatch, bob_fails=True)
    r = foto(BIEN, libro / "x.png", "rapida")
    assert calls == ["bob", "blender"] and r.motor["motor"] == "blender"
    [aviso] = [a for a in r.avisos if a.codigo == "MOTOR"]
    assert aviso.huella == "MOTOR:bob_fallo:BOB_FALLO"


def test_explicit_bob_without_binary_paints_nothing(libro, monkeypatch):
    monkeypatch.setenv("ISYVG_BOB", str(libro / "nada"))
    with pytest.raises(MotorError, match="SIN_BOB"):
        foto(BIEN, libro / "x.png", "rapida", motor="bob")
    assert not (libro / "x.png").exists()


def test_env_and_bad_motor(libro, monkeypatch):
    calls = _fake_engines(monkeypatch)
    monkeypatch.setenv("ISYVG_MOTOR", "blender")
    assert foto(BIEN, libro / "x.png", "rapida").motor["motor"] == "blender"
    assert calls == ["blender"]
    with pytest.raises(ValueError, match="motor debe ser"):
        foto(BIEN, libro / "y.png", "rapida", motor="cycles")


# ------------------------------------------------------------ fake binary
def test_bob_tirar_with_a_fake_binary(libro, monkeypatch):
    fake = libro / "bob-falso"
    fake.write_text("""#!/usr/bin/env python3
import json, sys
from PIL import Image
args = sys.argv[1:]
if "--render" in args:
    Image.new("RGB", (64, 40), (90, 80, 70)).save(args[args.index("--render") + 1])
print(json.dumps({"ok": True, "warnings": [],
                  "visibility": {"parts": {"c0__cuerpo0": {"visible_pixels": 100,
                                                             "visible_bbox_px": [1, 2, 30, 40]}}}}))
""")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("ISYVG_BOB", str(fake))
    plano = resolver(BIEN)
    out = bob.tirar(plano, libro / "x.png", "rapida")
    assert out["motor"] == "bob" and out["tamano"] == (640, 400)
    assert out["visibilidad"][plano.cosas[0].id]["pixeles"] == 100
    assert (libro / "x.png").is_file()


# -------------------------------------------------------------- real Bob
@pytest.mark.skipif(not bob.encontrar(), reason="sin binario de Bob (ISYVG_BOB)")
def test_real_bob_paints_and_repeats(libro):
    a = foto(BIEN, libro / "a.png", "rapida", motor="bob")
    foto(BIEN, libro / "b.png", "rapida", motor="bob")
    assert a.motor["motor"] == "bob" and a.motor["visibilidad"]
    assert (libro / "a.png").read_bytes() == (libro / "b.png").read_bytes()
