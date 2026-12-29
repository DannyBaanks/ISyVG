"""The air of a scene: what warm, cold and moving things do to it."""

import json
import os
from dataclasses import replace

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")

from isyvg.escenas import Rechazo, aire, cycles, fisica, foto, nubes, resolver, video
from isyvg.escenas.aire import CUARTO, RHO_CP, Aire, Estela, Fuente, Humo, repartir

TAZA = {"pieza": "taza", "contenido": "cafe", "caliente": True}
try:
    fisica._motor()
    HAY = True
except Exception:
    HAY = False
rapier = pytest.mark.skipif(not HAY, reason="no hay Rapier: npm --prefix isyvg/escenas/motor ci")


def caja(**k):
    """A small room over a table."""
    a = Aire((-0.08, -0.08, -0.015), (0.08, 0.08, 0.24), paso=0.006, hilos=2, **k)
    a.pone_solidos(a.lo[2] + a.x[..., 2] * a.h)
    return a


def altura(a, z):
    return int(round((z - a.lo[2]) / a.h))


@pytest.fixture(scope="module")
def pluma():
    """Air over something of 4 W, already on its way, and the heat that crossed two heights."""
    a, f = caja(), Fuente(np.zeros(3), 0.03, 4.0, 0.001, Humo())
    e, pasa = Estela(f, 40_000), []
    for i in range(170):
        a.paso([f])
        e.paso(a)
        if i >= 90:
            pasa.append([(a.c[:, :, altura(a, z), 2] * a.c[:, :, altura(a, z), 3]).sum() * a.h ** 2 * RHO_CP for z in (0.05, 0.1)])
    return a, e, np.mean(pasa, 0)


def test_warm_air_rises_and_carries_the_heat_it_got(pluma):
    a, _, pasa = pluma
    assert 0.2 < a.c[..., 2].max() < 1.0           # m/s over 4 W, as over a cup
    assert all(4.0 * 0.65 < w < 4.0 * 1.35 for w in pasa)


def test_air_does_not_pile_up_nor_cross_the_table(pluma):
    a, _, _ = pluma
    abajo = a.c[:, :, 0, :3]
    assert abs(abajo).max() < 0.02
    a = caja()
    a.c[..., :3] = np.random.default_rng(1).normal(size=(*a.n, 3)).astype(np.float32)
    junta = lambda: abs(sum(a.k[..., j] * np.fft.rfftn(a.c[..., j]) for j in range(3))).mean()
    antes = junta()
    a._proyecta()
    assert junta() < antes * 0.02


def test_smoke_goes_up_in_a_thread_and_none_is_lost_while_inside(pluma):
    a, e, _ = pluma
    assert e.p[:, 2].max() > 0.15 and e.p[:, 2].min() > -0.004
    lo, g = e.sombra(a, 0.004)
    assert g.sum() * 0.004 ** 3 == pytest.approx(len(e.p) * e.m * 4.4, rel=1e-3)


def test_cold_fog_falls_and_spreads():
    a = caja(cerrada=True)
    x = a.lo + a.x * a.h
    a.c[..., 3] = -30.0 * ((np.hypot(x[..., 0], x[..., 1]) < 0.03) & (x[..., 2] > 0) & (x[..., 2] < 0.08))
    frio = lambda: np.average(x[..., 2], weights=np.maximum(-a.c[..., 3], 0))
    antes, ancho = frio(), np.average(np.hypot(x[..., 0], x[..., 1]), weights=-a.c[..., 3])
    for _ in range(24):
        a.paso()
    assert frio() < antes * 0.7
    assert np.average(np.hypot(x[..., 0], x[..., 1]), weights=np.maximum(-a.c[..., 3], 0)) > ancho * 1.4


def test_the_same_scene_gives_the_same_air():
    def uno():
        a = caja()
        for _ in range(5):
            a.paso([Fuente(np.zeros(3), 0.02, 3.0, 0.0, Humo())])
        return a.c
    assert np.array_equal(uno(), uno())


def test_steam_fades_where_the_mix_is_dry_and_smoke_does_not():
    v = nubes.VAPOR
    q = v.queda(np.array([0.3, 2, 6, 20], np.float32))
    assert q[0] == 0 and q[1] < 0.15 and q[2] > 0.3 and q[3] > 0.3
    assert (nubes.MECHA.queda(np.array([0.1, 50.0])) == 1).all()
    assert nubes.BAJA.queda(np.array([-34.0]))[0] > 0.8 and nubes.BAJA.queda(np.array([-0.2]))[0] == 0
    assert 0.015 < aire.satura(CUARTO) < 0.0185    # the tables say 17.3 g/m³


def test_sharing_out_keeps_the_sum_and_the_place():
    p = np.array([[0.1, 0.2, 0.3], [0.112, 0.2, 0.3]], np.float32)
    lo, g = repartir(p, np.array([1.0, 3.0]), 0.004)
    assert g.sum() == pytest.approx(4)
    ejes = [lo[k] + np.arange(g.shape[k]) * 0.004 for k in range(3)]
    assert (g.sum((1, 2)) * ejes[0]).sum() / 4 == pytest.approx(0.109, abs=1e-5)


# ------------------------------------------------------------ in a scene
@pytest.fixture
def chico(monkeypatch):
    monkeypatch.setattr(nubes, "CELDAS", 40_000)
    monkeypatch.setattr(nubes, "DETALLE", {"rapida": (30_000, 0.003), "normal": (30_000, 0.003)})


def test_a_hot_cup_steams_over_its_mouth(chico, monkeypatch):
    monkeypatch.setattr(nubes, "CELDAS", 110_000)
    p = resolver({"cosas": [TAZA]})
    a = nubes.Ambiente(p, "rapida", 2).corre(1.1)
    dice, m = a.nubes()
    d, g = dice[0], m[dice[0]["clave"]]
    c = p.cosas[0]
    xyz = np.stack(np.meshgrid(*(d["lo"][k] + np.arange(g.shape[k]) * d["celda"] for k in range(3)), indexing="ij"), -1)
    r = np.hypot(xyz[..., 0] - c.at[0], xyz[..., 1] - c.at[1])
    bajo = xyz[..., 2] < c.alto * 0.95
    assert g.sum() > 0 and (g * (xyz[..., 2] > c.alto)).sum() > 0.1 * g.sum()
    assert (g * (bajo & (r > c.alto * 0.52))).sum() < 0.02 * g.sum()      # it does not go through the cup
    assert g.max() < 200


def test_only_what_is_asked_floats():
    assert not nubes.hay(resolver({"cosas": [TAZA | {"caliente": False}, {"pieza": "vela"}]}))
    for s in ({"cosas": [TAZA]}, {"cosas": [{"pieza": "vela", "apagada": True}]}, {"niebla": "ligera", "cosas": [{"pieza": "taza"}]}):
        assert nubes.hay(resolver(s))
    assert nubes.Ambiente(resolver({"niebla": "densa", "cosas": [{"pieza": "taza"}]})).nubes() == ([], {})


def test_a_candle_put_out_has_no_flame_and_leaves_room_for_its_smoke():
    from isyvg.escenas.escena import malla
    a, b = (resolver({"cosas": [{"pieza": "vela", "apagada": q}]}) for q in (False, True))
    assert "flama" in [p.papel for p in malla(a.cosas[0])] and "flama" not in [p.papel for p in malla(b.cosas[0])]
    lejos = lambda p: np.linalg.norm(np.array(p.ojo) - p.mira)
    assert lejos(b) > lejos(a) * 1.3


@pytest.mark.parametrize("escena, codigo", [
    ({"niebla": "espesa", "cosas": [{"pieza": "taza"}]}, "NIEBLA_DESCONOCIDA"),
    ({"cosas": [{"pieza": "taza", "caliente": True}]}, "NO_HUMEA"),
    ({"cosas": [{"pieza": "botella", "contenido": "agua", "caliente": True}]}, "NO_HUMEA"),
    ({"cosas": [{"pieza": "taza", "apagada": True}]}, "NO_SE_APAGA"),
    ({"cosas": [TAZA | {"caliente": "si"}]}, "SI_O_NO"),
])
def test_what_cannot_float_is_said(escena, codigo):
    with pytest.raises(Rechazo) as e:
        resolver(escena)
    assert codigo in [p.codigo for p in e.value.problemas]


def test_bob_does_not_get_clouds(tmp_path):
    with pytest.raises(cycles.MotorError) as e:
        foto({"cosas": [TAZA]}, tmp_path / "a.png", motor="bob")
    assert e.value.codigo == "BOB_SIN_HUMO"


def test_what_moves_pushes_the_air(chico):
    p = resolver({"niebla": "baja", "cosas": [{"pieza": "naranja"}]})
    a = nubes.Ambiente(p, "rapida", 2)
    c = p.cosas[0]
    R, q = nubes._puesta(c)
    donde = q + [0.05, 0, 0]
    i = tuple(np.round((donde - a.aire.lo) / a.aire.h).astype(int))
    antes = a.aire.c[i][0]
    for k in range(1, 4):
        a.corre(1 / 24, [replace(c, pose=(R, q + [0.012 * k, 0, 0]))])
    assert a.aire.c[i][0] > antes + 0.08           # 0.29 m/s behind it
    a.corre(1 / 24, [replace(c, pose=(R, q + [0.036, 0, 0]))])
    assert a.aire.va is None


@rapier
def test_a_video_may_be_only_smoke():
    plan = video.planificar({"video": {"segundos": 0.5, "fps": 12}, "cosas": [{"pieza": "vela", "apagada": True}]})
    planos, _, _ = video.simular(plan)
    assert len(planos) == 6 and nubes.hay(planos[0])


@rapier
@pytest.mark.skipif(not os.environ.get("ISYVG_FOTO"), reason="pinta de verdad: ISYVG_FOTO=1 (tarda)")
def test_blender_paints_what_floats(tmp_path, monkeypatch, chico):
    from PIL import Image
    monkeypatch.setattr(cycles, "CALIDAD", {"rapida": ((160, 100), 8)})
    monkeypatch.setattr(cycles, "CON_NUBES", {"rapida": 8})
    lee = lambda p: np.asarray(Image.open(p).convert("RGB"), float)
    base = {"lugar": "estudio_oscuro", "luz": "estudio"}
    humea = foto(base | {"cosas": [TAZA]}, tmp_path / "a.png", "rapida")
    assert humea.motor["motor"] == "blender"
    monkeypatch.setattr(nubes, "hay", lambda p: False)
    cycles.tirar(resolver(base | {"cosas": [TAZA]}), tmp_path / "b.png", "rapida")
    monkeypatch.undo()
    monkeypatch.setattr(cycles, "CALIDAD", {"rapida": ((160, 100), 8)})
    arriba = np.s_[5:40, 50:110]
    assert (lee(tmp_path / "a.png")[arriba] - lee(tmp_path / "b.png")[arriba]).mean() > 1.5
    monkeypatch.setattr(nubes, "CELDAS", 40_000)
    monkeypatch.setattr(nubes, "DETALLE", {"rapida": (30_000, 0.003), "normal": (30_000, 0.003)})
    video.video(base | {"video": {"segundos": 0.5, "fps": 12}, "cosas": [{"pieza": "vela", "apagada": True}]}, tmp_path / "v")
    a, b = (lee(tmp_path / "v" / f"cuadro_{n:03d}.png") for n in (0, 5))
    assert 0.05 < abs(a - b).mean() < 20
    assert json.loads((tmp_path / "v" / "acta.json").read_text())["pintura"]["motor"] == "blender"
