"""An animal that moves: how its body bends, and that it has reasons to."""

import json
import os

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")

from isyvg.escenas import Rechazo, animal, animal_vivo, cycles, fisica, pelo, pelo_vivo, video  # noqa: E402
from isyvg.escenas.animal_vivo import NOMBRES, Postura, amarrar, vivir  # noqa: E402
from isyvg.escenas.cycles import MotorError  # noqa: E402
from isyvg.escenas.pelo_vivo import HZ, Pose  # noqa: E402

ALTO = 0.36
K = ALTO / 32.3


def _hay_rapier():
    try:
        return bool(fisica._motor())
    except MotorError:
        return False


rapier = pytest.mark.skipif(not _hay_rapier(), reason="sin Rapier (isyvg/escenas/motor: bun install)")


def cm(*p):
    return np.array(p, float) * K


def quieta(**giros):
    g = np.zeros((len(NOMBRES), 3))
    for k, v in giros.items():
        g[NOMBRES.index(k)] = v
    return Postura(g)


@pytest.fixture(scope="module")
def sin_cola():
    a = animal.gato()
    return animal.replace(a, huesos=[h for h in a.huesos if h.zona != "cola"])


@pytest.fixture(scope="module")
def cola():
    a = animal.gato()
    return animal.replace(a, huesos=[h for h in a.huesos if h.zona == "cola"], oidos=False, ojos=False)


def pasa(desde, hacia, segundos=3.0, dura=1.0):
    """Something that goes from one place to another and stops: {name: (place, speed)} at each step."""
    a, b, out = np.array(desde, float), np.array(hacia, float), []
    for n in range(round(segundos * HZ)):
        t = n / HZ
        out.append({"cosa": (a + (b - a) * min(t / dura, 1), (b - a) / dura * (t < dura))})
    return out


# ------------------------------------------------------------------ joints
def test_at_rest_nothing_moves(sin_cola):
    x = np.stack([cm(0, -8, 24), cm(4, 4, 6), cm(2.4, -7, 1)])
    pose = amarrar(sin_cola, x, K).pose(quieta())
    assert np.allclose(pose.lleva(x), x) and np.allclose(pose.trae(pose.lleva(x)), x)


def test_the_head_turns_as_one_and_the_feet_stay(sin_cola):
    cara = np.stack([cm(*p) for p in ((0, -8.8, 24.3), (2.6, -5, 26), (-2.6, -5, 26), (0, -7.4, 22.0), (0, -4.8, 28))])
    patas = np.stack([cm(2.4, -7, 1), cm(-5, 0, 3), cm(0, 10, 5)])
    x = np.concatenate([cara, patas])
    p = quieta(cuello=(0, 0, 0.4), cabeza=(0, 0, 0.6))
    y = amarrar(sin_cola, x, K).pose(p).lleva(x)
    lejos = lambda q: np.linalg.norm(q[:, None] - q[None], axis=2)
    assert np.allclose(lejos(y[:5]), lejos(cara), atol=0.02 * K)           # no feature drifts from another
    assert np.allclose(y[5:], patas)
    rumbo = y[0] - y[4]
    antes = cara[0] - cara[4]
    assert np.arctan2(rumbo[0], -rumbo[1]) - np.arctan2(antes[0], -antes[1]) == pytest.approx(1.0, abs=0.02)


def test_the_skin_of_the_neck_bends_without_breaking(sin_cola):
    v = np.stack([cm(0, 3.0 - 0.12 * i, 15 + 0.25 * i) for i in range(36)])         # up the nape, 0.28 cm at a time
    y = amarrar(sin_cola, v, K).pose(quieta(cuello=(0, 0, 0.45), cabeza=(0, 0, 0.65))).lleva(v)
    tramo = np.linalg.norm(np.diff(y, axis=0), axis=1) / np.linalg.norm(np.diff(v, axis=0), axis=1)
    assert 0.8 < tramo.min() and tramo.max() < 1.6


def test_the_tail_keeps_its_length_and_leaves_the_paws(cola):
    x = np.array(animal_vivo.COLA + [cola.huesos[-1].b], float) * K
    giros = {f"cola{i}": (0, 0, 0.2) for i in range(2, 7)}
    y = amarrar(cola, x, K).pose(quieta(**giros)).lleva(x)
    largo = lambda q: np.linalg.norm(np.diff(q, axis=0), axis=1).sum()
    assert largo(y) == pytest.approx(largo(x), rel=0.03)
    assert y[-1, 0] > x[-1, 0] + 0.04 and np.allclose(y[:, 2], x[:, 2])       # away from the body, flat on the table


# --------------------------------------------------------------- attention
def test_it_turns_to_what_moves_eyes_first():
    p = vivir(ALTO, Pose(), pasa((-0.3, -0.3, 0.04), (0.3, -0.3, 0.04)))
    cabeza = np.array([x.giros[0, 2] + x.giros[1, 2] for x in p])
    ojos = np.array([x.ojos[0] for x in p])
    pronto = round(0.22 * HZ)
    assert ojos[pronto] < -0.2 and abs(cabeza[pronto]) < abs(ojos[pronto])        # at first only the eyes got there
    assert cabeza[:round(0.6 * HZ)].min() < -0.15 and cabeza[round(1.7 * HZ)] > 0.4      # it was followed from side to side
    donde = np.arctan2(0.3, 0.3 - 4.5 * K)
    assert cabeza[round(1.7 * HZ)] + ojos[round(1.7 * HZ)] == pytest.approx(donde, abs=0.08)


def test_seen_from_another_side_it_turns_the_other_way():
    media = Pose(np.diag([-1.0, -1.0, 1.0]))          # sitting with its back to the camera
    p = vivir(ALTO, media, pasa((0.1, 0.4, 0.04), (0.3, 0.3, 0.04)))
    assert p[round(1.5 * HZ)].giros[:2, 2].sum() < -0.3


def test_with_nothing_to_see_it_stays_calm_but_alive():
    p = vivir(ALTO, Pose(), [{}] * (4 * HZ))
    cabeza = np.array([x.giros[0] + x.giros[1] for x in p])
    assert abs(cabeza).max() < 0.35 and np.ptp(cabeza[:, 2]) > 0.01
    assert np.ptp([x.aire for x in p]) > 1.5 and max(x.cierra for x in p) > 0.9
    inquieta = vivir(ALTO, Pose(), pasa((-0.3, -0.3, 0.04), (0.3, -0.3, 0.04), 4.0, 3.5))
    barre = lambda q: np.ptp([x.giros[-1, 2] for x in q])
    assert barre(inquieta) > 1.5 * barre(p)


def test_ears_turn_to_a_noise():
    paso = [{"cosa": (np.array([0.4, -0.1, 0.04]), np.zeros(3))}] * (2 * HZ)
    sin, con = vivir(ALTO, Pose(), paso), vivir(ALTO, Pose(), paso, [(0.5, (0.4, -0.1, 0.04), 1.0)])
    d = lambda n: np.linalg.norm(con[n].giros[2:4] - sin[n].giros[2:4], axis=1).min()
    assert d(round(0.55 * HZ)) < 0.02 < 0.2 < d(round(0.85 * HZ))


def test_it_moves_smoothly_and_the_same_every_time():
    que = pasa((-0.3, -0.3, 0.3), (0.3, -0.2, 0.04), dura=0.4)
    a, b = (vivir(ALTO, Pose(), que, [(0.4, (0.3, -0.2, 0), 1.0)], 7) for _ in range(2))
    ga, gb = (np.array([x.giros for x in p]) for p in (a, b))
    assert np.array_equal(ga, gb)
    assert abs(np.diff(ga, axis=0)).max() * HZ < 9.0          # rad/s: no joint jumps


# --------------------------------------------------------------- in a video
GATO = {"id": "gato", "pieza": "gato"}


def test_the_words():
    assert video.planificar({"cosas": [GATO]}).cuerpos[0]["fijo"]            # alone is enough: it is alive
    with pytest.raises(Rechazo, match="se mueve solo"):
        video.planificar({"cosas": [GATO | {"movimiento": "cae"}]})


@rapier
def test_things_bump_into_it_and_it_stays():
    escena = {"video": {"segundos": 2, "fps": 24}, "cosas": [GATO, {"pieza": "naranja", "junto_a": "gato", "lado": "delante", "separacion_cm": 8, "movimiento": "cae", "desde_cm": 1, "empuje": "medio"}]}
    plan = video.planificar(escena)
    planos, sale, avisos = video.simular(plan)
    assert ["gato", "naranja"] in [sorted(t["entre"]) for t in sale["toques"]]
    p = [f["cosas"]["gato"]["p"] for f in sale["cuadros"]]
    assert p[0] == p[-1] and all(f["cosas"]["naranja"]["p"][1] < -0.08 for f in sale["cuadros"])


@rapier
def test_its_coat_goes_with_it():
    chico = {"video": {"segundos": 0.5, "fps": 12}, "cosas": [GATO | {"alto_cm": 16, "pelo": {"largo_cm": 4}}]}
    plan = video.planificar(chico)
    _, sale, _ = video.simular(plan)
    vivo = video.mecer(plan, sale, hilos=4)["gato"]
    assert len(vivo.posturas) == 6 and [t.formas.shape[:2] for t in vivo.trozos] == [(6, len(t.abrigo.largo)) for t in vivo.trozos]
    colores = [np.array(c) for c in ((0.5, 0.2, 0.1), (0.1, 0.05, 0.02), (0.8, 0.7, 0.6))]
    vivo.peinar(0.002, colores)
    pieles, hebras, ojos, parpados = vivo.cuadro(5, [pelo_vivo.mesa(0.0)])
    assert len(ojos) == len(parpados) == 2
    raices = hebras[0].puntos[:, 0]
    cerca = min(np.linalg.norm(pieles[1] - raices[i], axis=1).min() for i in np.flatnonzero(raices[:, 2] > 0.125)[:20])
    assert cerca < 0.002                      # the hair of the head is on the head
    assert all(np.isfinite(h.puntos).all() for h in hebras)
    # From closer the same coat gets more and thinner strands, up to its cap.
    menos, grueso = len(vivo.capas[0][0].raiz), vivo.capas[0][0].grueso
    vivo.peinar(0.0004, colores, 60_000)
    assert menos < len(vivo.capas[0][0].raiz) <= 63_000 and vivo.capas[0][0].grueso < grueso


@rapier
@pytest.mark.skipif(not os.environ.get("ISYVG_FOTO"), reason="pinta de verdad: ISYVG_FOTO=1 (tarda)")
def test_blender_paints_a_cat_that_moves(tmp_path, monkeypatch):
    from PIL import Image
    monkeypatch.setattr(cycles, "CALIDAD", {"rapida": ((160, 100), 8)})
    monkeypatch.setattr(cycles, "CUADRO", {"rapida": (8, 300_000)})
    r = video.video({"video": {"segundos": 0.5, "fps": 12}, "cosas": [GATO | {"pelo": "largo"}]}, tmp_path)
    a, b = (np.asarray(Image.open(tmp_path / f"cuadro_{n:03d}.png"), float) for n in (0, 5))
    assert r.pintura["motor"] == "blender" and 0.05 < abs(a - b).mean() < 20
    assert json.loads((tmp_path / "acta.json").read_text())["pintura"]["mechones"]["gato"] > 1000
