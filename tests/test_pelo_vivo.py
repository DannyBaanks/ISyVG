"""Hair in motion: inertia, air, what presses it and what it does to a falling body."""

import json
import os

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")

from isyvg.escenas import Rechazo, cycles, fisica, formas, pelo, pelo_vivo, video  # noqa: E402
from isyvg.escenas.cycles import MotorError  # noqa: E402
from isyvg.escenas.pelo_vivo import HZ, Pose, Vivo  # noqa: E402

QUIETO = Pose()
BOLA = {"pieza": "esfera", "id": "bola", "material": "pelaje", "alto_cm": 12, "pelo": {"tipo": "largo"}}


def _hay_rapier():
    try:
        return bool(fisica._motor())
    except MotorError:
        return False


rapier = pytest.mark.skipif(not _hay_rapier(), reason="sin Rapier (isyvg/escenas/motor: bun install)")


def abrigo(largo=0.05, peso=1.0, alto=0.07):
    pieles = [(p.verts - np.array([0, 0, alto / 2]), p.caras) for p in formas.hacer("esfera", alto)]
    f = pelo.Formato(largo=largo, peso=peso)
    return pelo.pelaje(pieles, f, pelo.hondura(pieles, f), suelo=-9.0)


@pytest.fixture(scope="module")
def colgado():
    """A long coat after hanging still for a second."""
    v = Vivo(abrigo())
    for _ in range(HZ):
        v.paso(QUIETO)
    return v


def copia(v):
    out = object.__new__(Vivo)
    out.__dict__.update({k: x.copy() if isinstance(x, np.ndarray) else x for k, x in v.__dict__.items()})
    return out


class Lejos:
    """A skin that is never in the way."""
    def mira(self, x):
        return np.ones(x.shape[:-1]), np.broadcast_to([0.0, 0.0, 1.0], x.shape)


# ----------------------------------------------------------------- one rod
def test_one_lock_swings_at_the_pace_of_theory():
    largo, s = 0.05, np.arange(pelo.NODOS + 1) / pelo.NODOS * 0.05
    f, sale = pelo.Formato(largo=largo), np.array([[0.0, 0.0, 1.0]])
    q = np.zeros((1, pelo.NODOS + 1, 3))
    q[0, :, 0] = 0.1 * s * s / largo
    q[0, :, 2] = np.sqrt(s ** 2 - q[0, :, 0] ** 2)
    v = Vivo(pelo.Pelaje(f, np.zeros((1, 3)), sale, np.array([largo]), q, [], 0.01, Lejos(), None, sale, np.zeros(1)), roce=(0, 0), aire=False)
    v.peso[:] = 0
    x = np.array([v.paso(QUIETO).q[0, -1, 0] for _ in range(HZ)])
    cruza = np.flatnonzero((x[:-1] > 0) & (x[1:] <= 0))
    teoria = 3.516 / (2 * np.pi) * np.sqrt(pelo.G / (f.caida() * largo))    # first mode of a cantilever
    assert HZ / np.diff(cruza).mean() == pytest.approx(teoria, rel=0.05)
    picos = [abs(x[a:a + 60]).max() for a in cruza]
    assert all(b < a for a, b in zip(picos, picos[1:]))        # it never gains from nowhere


# ------------------------------------------------------------------ a coat
def test_left_alone_it_stays_as_the_picture_has_it():
    a = abrigo(0.02)
    v = Vivo(a)
    for _ in range(HZ // 2):
        v.paso(QUIETO)
    assert v.quieto
    assert np.linalg.norm(v.forma() - a.forma, axis=-1).mean() < 1e-4


def test_it_stays_behind_when_the_body_leaves_and_comes_back(colgado):
    v, antes = copia(colgado), colgado.forma()[:, -1]
    for n in range(1, 13):         # 0.05 s at 6 m/s²
        v.paso(Pose(va=np.array([3.0 * (n / HZ) ** 2, 0, 0])))
    atras = (v.forma()[:, -1] - antes)[:, 0].mean()
    assert atras < -0.002
    for _ in range(2 * HZ):
        v.paso(v.pose)
    assert v.quieto
    assert np.linalg.norm(v.forma()[:, -1] - antes, axis=-1).mean() < 0.003


def test_air_lifts_it_in_a_fall_and_wet_hair_less(colgado):
    def cae(v):
        reposo, z, w = v.forma()[:, -1, 2].mean(), 0.0, 0.0
        for _ in range(HZ // 4):
            w -= pelo.G / HZ
            z += w / HZ
            v.paso(Pose(va=np.array([0, 0, z])))
        return v.forma()[:, -1, 2].mean() - reposo
    seco = cae(copia(colgado))
    mojado = Vivo(abrigo(peso=5))
    for _ in range(HZ // 2):
        mojado.paso(QUIETO)
    assert seco > 0.006
    assert pelo_vivo.soplo(pelo.Formato(peso=5)) == pytest.approx(pelo_vivo.soplo(pelo.Formato()) / 5)
    assert cae(mojado) < seco


def test_it_gives_under_a_lid_and_rises_again(colgado):
    v, antes = copia(colgado), colgado.forma()
    punta = (v.p.raiz[:, None] + antes)[..., 2].max()
    piel = v.p.raiz[:, 2].max()
    baja = piel + 0.006
    assert punta > piel + 0.012

    def tapa(z):
        return lambda x: (z - x[..., 2], np.array([0.0, 0.0, -1.0]))
    for n in range(HZ // 2):
        v.paso(QUIETO, [tapa(max(baja, punta + 0.001 - 0.1 * n / HZ))])
    arriba = (v.p.raiz[:, None] + v.forma())[..., 2]
    assert np.quantile(arriba, 0.995) < baja + 0.0005 and arriba.max() < baja + 0.002
    d = v.p.campo.mira(v.p.raiz[:, None] + v.forma()[:, 2:])[0]
    assert np.quantile(d, 0.01) > -0.0005          # pressed against the skin, not into it
    for _ in range(2 * HZ):
        v.paso(QUIETO)
    assert (v.p.raiz[:, None] + v.forma())[..., 2].max() > punta - 0.004


def test_locks_keep_their_length_and_bunches_change_nothing(colgado):
    a = colgado.p
    camino = [(Pose(va=np.array([0.02 * np.sin(n / 9), 0, 0.2])), False) for n in range(41)]
    todo = pelo_vivo.mover(a, camino, [], 10, 3)
    assert todo.shape == (3, len(a.largo), pelo.NODOS + 1, 3)
    tramo = np.linalg.norm(np.diff(todo[-1], axis=1), axis=-1) * pelo.NODOS
    assert np.allclose(tramo, a.largo[:, None], rtol=1e-4)
    junto = np.concatenate([pelo_vivo.mover(t, camino, [], 10, 3) for _, t in a.trozos(150)], 1)
    assert np.allclose(todo, junto, atol=1e-6)


# ------------------------------------------------------ the body under it
def cae(**mas):
    plan = video.planificar({"video": {"segundos": 2, "fps": 24}, "cosas": [BOLA | {"movimiento": "cae", "desde_cm": 30} | mas]})
    return plan, *video.simular(plan)


@rapier
def test_a_coat_swallows_the_blow_and_the_body_rests_inside_it():
    plan, _, sale, avisos = cae()
    assert not avisos
    z = np.array([f["cosas"]["bola"]["p"][2] for f in sale["cuadros"]])
    b = plan.cuerpos[0]["blando"]
    piel = 0.06 - b["alto"]
    assert piel + b["solido"] < z[-1] < 0.06 - 0.002        # sunk, and not down to the skin
    assert z.min() < z[-1] - 0.002                          # it goes further in when it lands, then comes back
    e = sale["energia"]
    assert e["mayor_subida_j"] < 0.02 * e["inicial_j"]
    toques = [t["rapidez"] for t in sale["toques"]]
    assert max(toques[1:], default=0) < 0.6 * toques[0]


@rapier
@pytest.mark.parametrize("tipo", ["corto", "medio", "largo"])
def test_it_sinks_until_the_pressed_hair_holds_its_weight(tipo):
    plan, _, sale, _ = cae(pelo={"tipo": tipo}, desde_cm=2)
    b = plan.cuerpos[0]["blando"]
    H, t, R = b["alto"], b["solido"], 0.06 - b["alto"]
    h = sale["cuadros"][-1]["cosas"]["bola"]["p"][2] - R
    # Worked out by hand: van Wyk's pressure added up under a ball on a flat table.
    sostiene = 2 * np.pi * R * b["dureza"] * t ** 3 * ((1 / h ** 2 - 1 / H ** 2) / 2 - (H - h) / H ** 3)
    assert sostiene == pytest.approx(sale["masas_kg"]["bola"] * fisica.G, rel=0.25)


@rapier
def test_an_orange_nests_in_a_furry_cushion():
    cojin = {"pieza": "caja", "id": "cojin", "material": "pelaje", "alto_cm": 14, "pelo": {"tipo": "largo"}}
    escena = {"video": {"segundos": 2, "fps": 24}, "cosas": [cojin, {"pieza": "naranja", "sobre": "cojin", "movimiento": "cae", "desde_cm": 8}]}
    with pytest.raises(Rechazo):       # a picture still has nobody to say how far it would sink
        video.resolver({"cosas": [cojin, {"pieza": "naranja", "sobre": "cojin"}]})
    plan = video.planificar(escena)
    _, sale, avisos = video.simular(plan)
    assert not avisos
    fin, r = sale["cuadros"][-1]["cosas"], plan.plano.cosas[1].alto / 2
    x, y, z = np.array(fin["naranja"]["p"]) - fin["cojin"]["p"]
    assert max(abs(x), abs(y)) < 0.02
    assert 0.07 - plan.cuerpos[0]["blando"]["alto"] < z - r < 0.07 - 0.003


@rapier
def test_mecer_gives_one_shape_per_frame():
    plan = video.planificar({"video": {"segundos": 0.5, "fps": 12}, "cosas": [BOLA | {"alto_cm": 6, "pelo": {"largo_cm": 3}, "movimiento": "cae", "desde_cm": 5}]})
    planos, sale, _ = video.simular(plan)
    a, f = video.mecer(plan, sale, hilos=1)["bola"]
    b, g = video.mecer(plan, sale, hilos=2)["bola"]
    assert f.shape == (6, len(a.largo), pelo.NODOS + 1, 3) and np.array_equal(f, g)
    pose = planos[-1].cosas[0].pose
    h = pelo.peinar(a, 0.002).hebras(f[-1], *pose, [pelo_vivo.mesa(0.0)])
    assert h.puntos[..., 2].min() >= 0


@rapier
@pytest.mark.skipif(not os.environ.get("ISYVG_FOTO"), reason="pinta de verdad: ISYVG_FOTO=1 (tarda)")
def test_blender_paints_the_coat_where_it_went(tmp_path, monkeypatch):
    from PIL import Image
    monkeypatch.setattr(cycles, "CALIDAD", {"rapida": ((160, 100), 8)})
    monkeypatch.setattr(cycles, "CUADRO", {"rapida": (8, 300_000)})
    escena = {"video": {"segundos": 0.5, "fps": 12}, "cosas": [BOLA | {"color": "rojo", "movimiento": "cae", "desde_cm": 12}]}
    r = video.video(escena, tmp_path)
    assert r.pintura["motor"] == "blender" and len(list(tmp_path.glob("cuadro_*.png"))) == 6
    rojo = lambda n: np.argwhere((lambda p: p[..., 0] > 1.6 * p[..., 1])(np.asarray(Image.open(tmp_path / f"cuadro_{n:03d}.png"), float)))[:, 0].mean()
    assert rojo(0) + 15 < rojo(5)
    assert json.loads((tmp_path / "acta.json").read_text())["pintura"]["mechones"]["bola"] > 100
