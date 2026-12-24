"""Bob for quick pictures, Blender for final ones: translator, selection, fallback, real Bob."""

import json
import os
import stat

import pytest

pytest.importorskip("numpy")
pytest.importorskip("PIL")

from isyvg.escenas import bob, corpus, cycles, fallos, foto, resolver  # noqa: E402
from isyvg.escenas.cycles import MotorError  # noqa: E402
from isyvg.escenas.escena import malla  # noqa: E402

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


def test_bob_gets_the_fine_mesh(tmp_path):
    """The coarse one is for measuring: its flat faces show in a picture."""
    plano = resolver({"cosas": [{"pieza": "esfera", "material": "oro"}]})
    _, duenos = bob.traducir(plano, tmp_path)
    [name] = duenos
    faces = sum(x.startswith("f ") for x in (tmp_path / f"{name}.obj").read_text().splitlines())
    coarse, fine = (sum(len(p.caras) for p in malla(plano.cosas[0], f)) for f in (False, True))
    assert faces > 0.9 * fine > 2 * coarse


def test_threads_reach_bob_and_default_to_half(tmp_path, monkeypatch):
    plano = resolver(BIEN)
    monkeypatch.setattr(os, "cpu_count", lambda: 12)
    for hilos, want in ((None, 6), (3, 3)):
        pipe, _ = bob.traducir(plano, tmp_path, hilos=hilos)
        assert f"threads={want}" in pipe.read_text()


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


def test_auto_paints_quick_pictures_with_bob(libro, monkeypatch):
    calls = _fake_engines(monkeypatch)
    r = foto(BIEN, libro / "x.png", "rapida")
    assert calls == ["bob"] and r.motor["motor"] == "bob"
    assert not [a for a in r.avisos if a.codigo == "MOTOR"]


@pytest.mark.parametrize("calidad", ["normal", "fina"])
def test_auto_paints_final_pictures_with_blender(libro, monkeypatch, calidad):
    calls = _fake_engines(monkeypatch)
    r = foto(BIEN, libro / "x.png", calidad)
    assert calls == ["blender"] and not [a for a in r.avisos if a.codigo == "MOTOR"]
    assert foto(BIEN, libro / "y.png", calidad, motor="bob").motor["motor"] == "bob"  # still can be forced


def test_auto_without_bob_falls_back_and_says_so(libro, monkeypatch):
    calls = _fake_engines(monkeypatch, bob_ok=False)
    r = foto(BIEN, libro / "x.png", "rapida")
    assert calls == ["blender"] and r.motor["motor"] == "blender"
    [aviso] = [a for a in r.avisos if a.codigo == "MOTOR"]
    assert aviso.huella == "MOTOR:sin_bob" and "ISYVG_BOB" in aviso.dice
    last = [*fallos.crudo()][-1]
    assert last["motor"]["motor"] == "blender"  # notebook knows who painted
    assert "MOTOR:sin_bob" in {f["huella"] for f in last["fallos"]} and "MOTOR:sin_bob" in fallos.indice()
    assert not [c for c in corpus.casos_locales() if c["espera"] == ["MOTOR:sin_bob"]]  # not the scene's fault


def test_auto_bob_failure_falls_back_and_says_so(libro, monkeypatch):
    calls = _fake_engines(monkeypatch, bob_fails=True)
    r = foto(BIEN, libro / "x.png", "rapida")
    assert calls == ["bob", "blender"] and r.motor["motor"] == "blender"
    [aviso] = [a for a in r.avisos if a.codigo == "MOTOR"]
    assert aviso.huella == "MOTOR:bob_fallo:BOB_FALLO" and aviso.huella in fallos.indice()


@pytest.mark.parametrize("body, code", [
    (b"\x7fELF not for this computer", "BOB_NO_ABRE"),
    (b"#!/bin/sh\necho '{\"ok\": true}'\n", "BOB_FALLO"),                            # says ok, leaves no picture
    (b"#!/bin/sh\necho x > medir.png\necho '{\"ok\": true}'\n", "BOB_FALLO"),        # leaves a broken one
])
def test_a_bad_bob_file_falls_back_instead_of_crashing(libro, monkeypatch, body, code):
    encontrar, tirar = bob.encontrar, bob.tirar
    calls = _fake_engines(monkeypatch)
    monkeypatch.setattr(bob, "encontrar", encontrar)
    monkeypatch.setattr(bob, "tirar", tirar)
    bad = libro / "bob"
    bad.write_bytes(body)
    bad.chmod(0o755)
    monkeypatch.setenv("ISYVG_BOB", str(bad))
    r = foto(BIEN, libro / "x.png", "rapida")
    assert calls == ["blender"] and f"MOTOR:bob_fallo:{code}" in {a.huella for a in r.avisos}
    with pytest.raises(MotorError, match=code):
        foto(BIEN, libro / "y.png", "rapida", motor="bob")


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


def _bola(path):
    """How far the outline of a lone gold ball is from round, in percent of its
    radius, and how much of its middle is gold. Flat faces show as corners."""
    import numpy as np
    from PIL import Image
    rgb = np.asarray(Image.open(path).convert("RGB")).astype(float)
    oro = rgb[..., 0] - rgb[..., 2]
    ys, xs = np.nonzero(oro > 25)
    r = (xs.max() - xs.min()) / 2
    cx, cy = (xs.max() + xs.min()) / 2, ys.min() + r
    a = np.radians(np.arange(-30, 211))  # not the bottom: it reflects on the table
    t = np.arange(1.15 * r, 0.85 * r, -0.1)[:, None]
    x, y = cx + t * np.cos(a), cy - t * np.sin(a)
    i, j = x.astype(int), y.astype(int)
    u, v = x - i, y - j
    s = (oro[j, i] * (1 - u) + oro[j, i + 1] * u) * (1 - v) + (oro[j + 1, i] * (1 - u) + oro[j + 1, i + 1] * u) * v
    borde = t[np.argmax(s > 22, axis=0), 0]
    # A perfect ball a bit off centre and stretched by the lens fits these five.
    A = np.stack([np.ones_like(a), np.cos(a), np.sin(a), np.cos(2 * a), np.sin(2 * a)], 1)
    resto = borde - A @ np.linalg.lstsq(A, borde, rcond=None)[0]
    yy, xx = np.mgrid[:rgb.shape[0], :rgb.shape[1]]
    return resto.std() / r * 100, (oro[(yy - cy) ** 2 + (xx - cx) ** 2 < (0.8 * r) ** 2] > 25).mean()


@pytest.mark.skipif(not bob.encontrar(), reason="sin binario de Bob (ISYVG_BOB)")
def test_real_bob_paints_a_round_gold_ball(libro, monkeypatch):
    """Looks at the pixels: notices alone let a disco ball through once."""
    bola = {"lugar": "estudio", "luz": "estudio", "cosas": [{"pieza": "esfera", "material": "oro"}]}
    foto(bola, libro / "fina.png", "rapida", motor="bob")
    monkeypatch.setattr(bob, "malla", lambda cosa, fino: malla(cosa, False))
    foto(bola, libro / "gruesa.png", "rapida", motor="bob")
    (fina, oro), (gruesa, _) = _bola(libro / "fina.png"), _bola(libro / "gruesa.png")
    assert oro > 0.9                                            # it is there and it is gold
    assert fina < 0.2 and fina < gruesa / 2, (fina, gruesa)     # and it is round
