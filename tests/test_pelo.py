"""Hair: one format, and its fall comes out of weight and stiffness."""

import os
from math import cos, sin

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")

from isyvg.escenas import Rechazo, bob, cycles, foto, resolver, revisar, video  # noqa: E402
from isyvg.escenas import formas, pelo  # noqa: E402

LARGO = pelo.Formato(largo=0.045)
BOLA = {"pieza": "esfera", "material": "pelaje", "alto_cm": 13}


def abrigo(f, pieza="esfera", alto=0.13):
    pieles, hondo = pelo.bajo_el_pelo([(p.verts, p.caras) for p in formas.hacer(pieza, alto, True)], f)
    return pelo.pelaje(pieles, f, hondo)


@pytest.fixture(scope="module")
def pesado():
    return abrigo(LARGO.con(peso=4))


@pytest.fixture(scope="module")
def ligero():
    return abrigo(LARGO.con(peso=0.3))


def exacta(gamma, n=3000):
    """Tip of a rod held level that bends under its own weight, integrated on its own."""
    def fin(k):
        t = x = z = 0.0
        h = 1 / n
        for i in range(n):
            s = i * h
            km, tm = k - h / 2 * gamma * (1 - s) * cos(t), t + h / 2 * k
            k -= h * gamma * (1 - s - h / 2) * cos(tm)
            x, z, t = x + h * cos(tm), z - h * sin(tm), t + h * km
        return k, x, z
    lo, hi = 0.0, gamma * 1.5
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if fin(mid)[0] > 0 else (mid, hi)
    return fin(lo)[1:]


# ---------------------------------------------------------------- behaviour
@pytest.mark.parametrize("gamma", (0.05, 0.5, 3, 20))
def test_a_hair_bends_as_the_physics_says(gamma):
    tip = pelo.colgar(np.array([[1.0, 0, 0]]), [gamma])[0, -1]
    assert np.allclose(tip[[0, 2]], exacta(gamma), atol=0.008) and abs(tip[1]) < 1e-6


def test_weight_and_length_decide_the_fall_and_nothing_else_is_asked():
    f = pelo.Formato(largo=0.02)
    assert f.con(largo=0.04).caida() == pytest.approx(8 * f.caida())       # length counts cubed
    assert f.con(peso=3).caida() == pytest.approx(3 * f.caida())
    assert f.con(grosor=f.grosor * 2).caida() == pytest.approx(f.caida() / 4)
    tips = pelo.colgar(np.tile([[0.8, 0, 0.6]], (4, 1)), [f.con(largo=x).caida() for x in (0.01, 0.03, 0.05, 0.08)])[:, -1, 2]
    assert (np.diff(tips) < 0).all() and tips[0] > 0.59 and tips[-1] < -0.5


def test_the_same_format_heavier_hangs(pesado, ligero):
    assert (pesado.forma[:, -1, 2] / pesado.largo).mean() < (ligero.forma[:, -1, 2] / ligero.largo).mean() - 0.25
    top = [np.percentile((p.raiz[:, None] + p.forma)[..., 2], 99.5) for p in (pesado, ligero)]
    assert top[0] < top[1] - 0.008


@pytest.mark.parametrize("pieza,f", [("esfera", LARGO.con(peso=4)), ("esfera", LARGO.con(peso=0.3)), ("esfera", pelo.Formato(largo=0.022)),
                                     ("caja", pelo.Formato(largo=0.022)), ("cilindro", pelo.Formato(largo=0.03, peso=2))])
def test_locks_keep_their_length_and_stay_out_of_things(pieza, f):
    p = abrigo(f, pieza)
    q = p.raiz[:, None] + p.forma
    e = np.diff(q, axis=1)
    size = np.linalg.norm(e, axis=2)
    assert np.isfinite(q).all() and (abs(size.sum(1) / p.largo - 1) < 0.05).mean() > 0.99
    assert (p.campo.mira(q[:, 2:])[0] > -0.001).mean() > 0.995 and q[..., 2].min() > -0.0005
    u = e / size[..., None]
    kink = np.degrees(np.arccos((u[:, 1:] * u[:, :-1]).sum(-1).clip(-1, 1))).max(1)
    assert np.percentile(kink, 97) < 50


# ----------------------------------------------------------------- drawing
def test_the_camera_changes_the_strands_and_not_the_coat(pesado):
    before = pesado.forma.copy()
    near, far = (pelo.dibujar(pesado, px, tope=60000) for px in (0.0004, 0.002))
    assert len(near.puntos) > 2 * len(far.puntos) and near.radio.max() < far.radio.max()
    assert (pesado.forma == before).all()
    for h in (near, far):     # the outline is the same coat
        assert np.allclose(np.percentile(h.puntos[..., 2], [5, 50, 99]), np.percentile(near.puntos[..., 2], [5, 50, 99]), atol=0.003)
        assert h.puntos[..., 2].min() >= 0 and h.tono.min() >= 0 and h.tono.max() <= 1


def test_same_coat_twice():
    f = pelo.Formato(largo=0.03)
    a, b = (pelo.dibujar(abrigo(f), 0.001) for _ in "ab")
    assert (a.puntos == b.puntos).all() and (a.radio == b.radio).all()


# -------------------------------------------------------------- vocabulary
def huellas(*cosas):
    with pytest.raises(Rechazo) as e:
        resolver({"cosas": list(cosas)})
    return {p.huella for p in e.value.problemas}


def test_words_only_change_the_values_of_one_format():
    a, b, c = (resolver({"cosas": [BOLA | {"pelo": k}]}).cosas[0].pelo for k in ("corto", "largo", {"tipo": "largo", "peso": 3}))
    assert a.con(largo=b.largo) == b and b.con(peso=3.0) == c
    assert resolver({"cosas": [BOLA]}).cosas[0].pelo == a
    assert not revisar({"cosas": [BOLA | {"pelo": "largo"}]}).avisos


def test_what_hair_cannot_do_is_told():
    assert huellas(BOLA | {"pelo": "lacio"}) == {"PELO_DESCONOCIDO:lacio"}
    assert huellas(BOLA | {"pelo": []}) == {"PELO_DESCONOCIDO:[]"}
    assert huellas(BOLA | {"pelo": {"caida": "abajo"}}) == {"CAMPO_DESCONOCIDO:pelo:caida"}
    assert huellas(BOLA | {"pelo": {"peso": 90}}) == {"PELO_VALOR:peso"}
    assert huellas(BOLA | {"pelo": {"largo_cm": True}}) == {"PELO_VALOR:largo_cm"}
    assert huellas(BOLA | {"alto_cm": 5, "pelo": "largo"}) == {"PELO_VALOR:mas_que_la_cosa"}
    assert huellas({"pieza": "taza", "pelo": "corto"}) == {"SIN_PELAJE:taza"}
    assert huellas({"id": "p", "pieza": "caja", "material": "pelaje", "alto_cm": 12}, {"pieza": "vela", "sobre": "p"}) == {"NO_APOYA:pelaje"}
    assert huellas({"id": "h", "pieza": "cuenco"}, BOLA | {"alto_cm": 5, "dentro": "h"}) == {"NO_VA_DENTRO:pelaje"}


def test_hair_goes_to_blender_and_never_to_bob(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(cycles, "tirar", lambda plano, out, cal, hilos: (seen.append(cal), pytest.importorskip("PIL.Image").new("RGB", (64, 40), (90, 90, 90)).save(out), {"tamano": (64, 40)})[2])
    monkeypatch.setattr(bob, "tirar", lambda *a: pytest.fail("Bob no lleva pelo"))
    foto({"cosas": [BOLA]}, tmp_path / "a.png", "rapida")
    assert seen == ["rapida"]
    with pytest.raises(cycles.MotorError, match="BOB_SIN_PELO"):
        foto({"cosas": [BOLA]}, tmp_path / "b.png", "rapida", motor="bob")
    monkeypatch.setattr(cycles, "filmar", lambda planos, pelajes, *a: seen.append(len(planos)))
    video.pintar([1, 2], tmp_path, pelajes={"esfera": ()})
    assert seen == ["rapida", 2]


@pytest.mark.skipif(not os.environ.get("ISYVG_FOTO"), reason="pinta de verdad: ISYVG_FOTO=1 (tarda)")
def test_a_furry_picture_covers_its_skin(tmp_path):
    from PIL import Image
    r = foto({"lugar": "estudio", "luz": "nublado", "cosas": [BOLA | {"color": "crema", "pelo": "medio"}]}, tmp_path / "x.png", "rapida")
    px = np.asarray(Image.open(r.foto).convert("L")).astype(float)
    x, y, w, h = (int(k * px.shape[1] / 480) for k in r.cosas[0]["caja"])
    middle = px[y + h // 3:y + 2 * h // 3, x + w // 3:x + 2 * w // 3]
    assert middle.mean() > 70 and np.percentile(middle, 2) > 25      # light hair, and no holes to the dark skin
