"""Videos: what is rejected, what the physics does, what reaches the picture."""

import json
import subprocess
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")

from isyvg.escenas import Rechazo, bob, corpus, fallos, fisica, resolver, video  # noqa: E402
from isyvg.escenas.cycles import MotorError  # noqa: E402
from isyvg.escenas.escena import malla, proyectar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
RETO = json.loads((RAIZ / "examples/escenas/video/naranja_que_cae.json").read_text())


def _hay_rapier():
    try:
        return bool(fisica._motor())
    except MotorError:
        return False


rapier = pytest.mark.skipif(not _hay_rapier(), reason="sin Rapier (isyvg/escenas/motor: bun install)")


@pytest.fixture
def libro(tmp_path, monkeypatch):
    monkeypatch.setenv("ISYVG_FALLOS", str(tmp_path / "fallos"))
    return tmp_path


@pytest.fixture(scope="module")
def reto():
    plan = video.planificar(RETO)
    return plan, *video.simular(plan)


def cambia(**cosa):
    s = json.loads(json.dumps(RETO))
    s["cosas"][2] |= cosa
    return s


# --------------------------------------------------------------- the words
@pytest.mark.parametrize("escena, huella", [
    (RETO | {"video": {"segundos": 60}}, "VIDEO:segundos"),
    (RETO | {"video": {"fps": 25}}, "VIDEO:fps"),
    (RETO | {"video": {"cuadros": 9}}, "CAMPO_DESCONOCIDO:video:cuadros"),
    (RETO | {"cosas": RETO["cosas"][:2]}, "SIN_MOVIMIENTO:nada"),
    (cambia(movimiento="explota"), "MOVIMIENTO:explota"),
    (cambia(desde_cm=-4), "DESDE:desde_cm"),
    (cambia(empuje="patada"), "EMPUJE:patada"),
    (cambia(empuje=["suave"]), "EMPUJE:['suave']"),
    (cambia(pieza="cuenco"), "SIN_FISICA:cuenco"),
    (cambia(pieza="vela"), "SE_DERRAMA:vela"),
    (cambia(pieza="taza", contenido="te"), "SE_DERRAMA:contenido"),
    (cambia(material="queso"), "MATERIAL_DESCONOCIDO:queso"),   # the picture's own rules still hold
])
def test_what_cannot_be_simulated_is_rejected(escena, huella):
    with pytest.raises(Rechazo) as e:
        video.planificar(escena)
    assert huella in {p.huella for p in e.value.problemas}


def test_push_or_height_alone_say_what_is_missing():
    s = cambia()
    del s["cosas"][2]["movimiento"]
    with pytest.raises(Rechazo, match="\"movimiento\": \"cae\""):
        video.planificar(s)


def test_a_picture_is_the_same_as_before():
    quieta = {k: v for k, v in RETO.items() if k != "video"} | {"cosas": RETO["cosas"][:2] + [{"pieza": "naranja"}]}
    assert all(c.pose is None for c in resolver(quieta).cosas)


def test_every_piece_is_either_simulated_or_refused():
    from isyvg.escenas.vocabulario import MATERIALES, PIEZAS
    for pieza in PIEZAS:
        if pieza not in fisica.SIN_FISICA:
            assert fisica.cuerpo(resolver({"cosas": [{"pieza": pieza}]}).cosas[0])["densidad"] > 0
    assert set(MATERIALES) <= set(fisica.MATERIA)


# -------------------------------------------------------------- the physics
@rapier
def test_it_falls_what_was_asked_and_as_things_fall(reto):
    plan, planos, sale, _ = reto
    z = [min(p.verts[:, 2].min() for p in malla(pl.cosas[2]) if p.papel == "naranja") for pl in planos]
    assert z[0] == pytest.approx(0.25, abs=1e-4)              # from its lowest point, not from its middle
    for n in range(1, 5):                                     # before touching: free fall
        assert z[n] == pytest.approx(0.25 - 9.81 / 2 * (n / 24) ** 2, abs=1e-3)
    assert min(z) > -0.0005                                   # and it never sinks into the table


@rapier
def test_the_painted_spin_is_the_real_one(reto):
    """One entry read Rapier's quaternion in another order: right path, wrong spin."""
    _, planos, sale, _ = reto
    for a, b, f, g in zip(planos, planos[1:], sale["cuadros"], sale["cuadros"][1:]):
        w = (np.array(f["cosas"]["naranja"]["w"]) + g["cosas"]["naranja"]["w"]) / 2
        if np.linalg.norm(np.array(f["cosas"]["naranja"]["w"]) - g["cosas"]["naranja"]["w"]) > 0.5:
            continue  # it hit something in between
        for ex in np.eye(3):                                  # each axis moves as the spin says
            va = a.cosas[2].pose[0] @ ex
            assert np.linalg.norm(b.cosas[2].pose[0] @ ex - (va + np.cross(w, va) / 24)) < 0.02
    assert abs(planos[-1].cosas[2].pose[0][2, 0]) > 0.5       # and it did roll


@rapier
def test_it_rolls_without_sliding_and_ends_asleep(reto):
    _, _, sale, notas = reto
    k = [f["cosas"]["naranja"] for f in sale["cuadros"]]
    rueda = k[18]
    assert rueda["v"][0] == pytest.approx(rueda["w"][1] * 0.037, abs=2e-3) and rueda["v"][0] > 0.05
    assert k[-1]["dormida"] and not notas
    pares = [tuple(t["entre"]) for t in sale["toques"]]
    assert pares.index(("mesa", "naranja")) < pares.index(("libro", "naranja"))


@rapier
def test_everything_on_the_table_has_weight(reto):
    _, _, sale, _ = reto
    assert set(sale["masas_kg"]) == {"libro", "taza", "naranja"} and 0.1 < sale["masas_kg"]["naranja"] < 0.2
    plan = video.planificar({"cosas": [{"pieza": "cilindro", "material": "madera"}, {"pieza": "esfera", "material": "acero", "junto_a": "cilindro",
                                        "lado": "izquierda", "movimiento": "cae", "desde_cm": 2, "empuje": "fuerte"}]})
    planos, _, _ = video.simular(plan)
    assert planos[-1].cosas[0].pose[1][0] > planos[0].cosas[0].pose[1][0] + 0.02   # hit, so it moved


@rapier
def test_energy_is_never_made_up_and_twice_is_the_same(reto):
    plan, _, sale, _ = reto
    assert sale["energia"]["mayor_subida_j"] < 1e-5 < sale["energia"]["inicial_j"] - sale["energia"]["final_j"]
    assert fisica.simular(plan.cuerpos, "mesa_madera", plan.cuadros, plan.fps) == sale


@rapier
def test_one_camera_that_sees_the_whole_fall(reto):
    _, planos, _, _ = reto
    assert len({(p.ojo, p.mira, p.lente, p.enfoque) for p in planos}) == 1
    for pl in planos:
        q = proyectar(pl, np.concatenate([p.verts for c in pl.cosas for p in malla(c)]))
        assert q[:, 0].min() >= 0 and q[:, 0].max() <= 960 and q[:, 1].min() >= 0 and q[:, 1].max() <= 600


@rapier
def test_what_goes_wrong_is_said_and_recorded(libro):
    orilla = {"escena": "orilla", "video": {"segundos": 2, "fps": 12}, "cosas": [
        {"pieza": "libro", "en_cm": [60, 0]}, {"pieza": "esfera", "material": "goma", "en_cm": [-60, 0], "movimiento": "cae", "desde_cm": 60, "empuje": "fuerte"}]}
    r = video.video(orilla, None, pinta=False)
    assert "NO_REPOSA:esfera" in {p.huella for p in r.avisos} and "NO_REPOSA:esfera" in fallos.indice()
    assert [c[1] for c in corpus.probar(corpus.casos_locales())] == ["con_foto"]   # a video case is not read as a picture
    with pytest.raises(Rechazo):
        video.video(cambia(empuje="patada") | {"escena": "otra"}, None, pinta=False)
    borde = {"video": {"segundos": 4, "fps": 12}, "cosas": [{"pieza": "esfera", "material": "goma", "en_cm": [0, -58]},
             {"pieza": "esfera", "material": "acero", "en_cm": [0, -45], "movimiento": "cae", "desde_cm": 1, "empuje": "fuerte"}]}
    assert "SE_CAYO:esfera" in {p.huella for p in video.video(borde, None, pinta=False).avisos}
    assert {"igual"} == {v for c, v, _ in corpus.probar(corpus.casos_locales()) if c["espera"] == ["EMPUJE:patada"]}


def test_without_rapier_it_says_how_to_install_it(tmp_path, monkeypatch):
    monkeypatch.setenv("ISYVG_RAPIER", str(tmp_path))
    with pytest.raises(MotorError, match="bun install"):
        fisica.simular([], "mesa_madera", 1, 24)


# -------------------------------------------------------------- the picture
@pytest.mark.skipif(not bob.encontrar(), reason="sin binario de Bob (ISYVG_BOB)")
def test_bob_puts_things_where_the_physics_says(tmp_path):
    """Bob reports the box around each part, so its order of turns can be checked."""
    rng = np.random.default_rng(4)
    pts = np.array([[x, y, z] for x in (-.08, .08) for y in (-.05, .05) for z in (-.02, .02)])
    for q in [*rng.normal(size=(6, 4)), [0, np.sqrt(.5), 0, np.sqrt(.5)], [0.5, 0.5, 0.5, 0.5]]:
        q = np.array(q) / np.linalg.norm(q)
        R, p = fisica.matriz(q), rng.uniform(-1, 1, 3)
        pipe = tmp_path / "caja.pipe"
        pipe.write_text("c = box(0.16, 0.1, 0.04)" + bob._pone((R, p)) + "\n")
        out = subprocess.run([bob.encontrar(), "eval", "--json", str(pipe)], capture_output=True, text=True).stdout
        box = json.loads(out[out.index("{"):])["parts"]["c"]
        want = pts @ R.T + p
        assert np.allclose(box["bbox_min"], want.min(0), atol=2e-3) and np.allclose(box["bbox_max"], want.max(0), atol=2e-3)


@rapier
@pytest.mark.skipif(not bob.encontrar(), reason="sin binario de Bob (ISYVG_BOB)")
def test_the_orange_is_painted_where_it_is(reto, tmp_path):
    """Bob says which pixels each part covers: the orange has to be there."""
    _, planos, _, _ = reto
    for pl in (planos[2], planos[22], planos[-1]):
        pipe, _ = bob.traducir(pl, tmp_path / "bob", spp=1, exposure=0)
        caja = bob._correr_bob(bob.encontrar(), pipe, "x.png", 120)["visibility"]["parts"]["c2__naranja0"]["visible_bbox_px"]
        q = proyectar(pl, next(p.verts for p in malla(pl.cosas[2], True) if p.papel == "naranja"), (640, 400))[:, :2]
        assert np.allclose(caja, [*q.min(0), *q.max(0)], atol=2), (caja, q.min(0), q.max(0))


@rapier
@pytest.mark.skipif(not bob.encontrar(), reason="sin binario de Bob (ISYVG_BOB)")
def test_frames_where_nothing_moves_are_not_painted_again(reto, tmp_path, monkeypatch):
    _, planos, _, _ = reto
    monkeypatch.setitem(video.CALIDAD, "rapida", ((64, 40), 4))
    veces, corre = [], bob._correr_bob
    monkeypatch.setattr(bob, "_correr_bob", lambda *a, **k: veces.append(a[2]) or corre(*a, **k))
    pngs, _ = video.pintar(planos[-3:], tmp_path)
    assert veces.count("cuadro.png") == 1 and len({p.read_bytes() for p in pngs}) == 1
