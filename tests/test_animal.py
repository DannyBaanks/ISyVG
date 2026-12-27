"""The cat: bones in zones, and a coat that reads them."""

import json
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")

from isyvg.escenas import Rechazo, animal, resolver, revisar, video  # noqa: E402
from isyvg.escenas import formas, pelo  # noqa: E402
from isyvg.escenas.cycles import animar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def piel():
    a = animal.gato()
    v, c, _ = animal.piel_malla(a.piel, np.array(a.caja[0], float), np.array(a.caja[1], float), 0.5)
    w, crece = a.pesos(v)
    return a, v, pelo.normales(v, c), w, crece


@pytest.fixture(scope="module")
def vestido():
    c = resolver({"cosas": [{"pieza": "gato", "giro": 25}]}).cosas[0]
    return c, *animar(c, 0.003)


def en(piel, *zonas):
    a, _, _, w, _ = piel
    return np.isin(w.argmax(1), [list(a.zonas).index(z) for z in zonas])


def test_surface_nets_find_a_ball():
    v, c, _ = animal.piel_malla(lambda x: np.linalg.norm(x, axis=-1) - 1, np.full(3, -1.5), np.full(3, 1.5), 0.1)
    assert abs(np.linalg.norm(v, axis=1) - 1).max() < 0.01
    assert pelo.area(v, c) == pytest.approx(4 * np.pi, rel=0.01)
    assert ((pelo.normales(v, c) * v).sum(1) > 0.9).all()        # and it faces out


def test_the_cat_is_a_cat_before_its_hair(piel):
    a, v, *_ = piel
    assert v[:, 2].min() > -0.2 and abs(v[:, 2].max() - a.alto) < 0.6
    head = v[(v[:, 2] > 22) & (v[:, 2] < 27)]
    body = v[(v[:, 2] > 5) & (v[:, 2] < 11)]
    assert 0.4 < np.ptp(head[:, 0]) / np.ptp(body[:, 0]) < 0.75
    ears = v[v[:, 2] > 30.5]
    assert (ears[:, 0] > 2).any() and (ears[:, 0] < -2).any() and not (abs(ears[:, 0]) < 2).any()
    left, right = (np.sort(np.where(v[:, 0] * s > 0, abs(v[:, 0]), 0)[v[:, 2] > 15])[-50:] for s in (-1, 1))
    assert np.allclose(left, right, atol=0.1)


def test_no_whorl_on_the_back(piel):
    a, v, n, w, crece = piel
    t = crece - (crece * n).sum(1, keepdims=True) * n
    back = en(piel, "lomo", "cuello", "costado", "anca") & (v[:, 2] > 4) & (v[:, 1] > 0)
    assert back.sum() > 300 and np.linalg.norm(t[back], axis=1).min() > 0.3       # it always has somewhere to go
    assert (t[back, 2] < 0.05).mean() > 0.97                                      # and it is down
    face = en(piel, "puente", "frente", "craneo") & (v[:, 1] < -5)
    assert ((t[face] * (v[face] - animal.NARIZ_GATO)).sum(1) > 0).all()           # on the face, away from the nose


def test_each_zone_wears_the_same_hair_its_own_way(piel):
    a, v, *_ = piel
    f = pelo.Formato(largo=0.018)
    r = a.reglas(f, 0.01)(v * 0.01)
    mean = lambda *z: r.largo[en(piel, *z) & (r.puebla > 0.5)].mean()
    assert mean("pecho") > 1.5 * mean("lomo") > 3 * mean("puente")
    assert (r.puebla[en(piel, "nariz")] < 0.6).any()
    assert np.allclose(a.reglas(f.con(largo=0.036), 0.01)(v * 0.01).largo, 2 * r.largo)      # longer everywhere, same cat


def test_the_coat_leaves_nose_and_eyes_clear(vestido):
    c, partes, (abrigo, bigotes), vivo = vestido
    assert [p.papel for p in partes] == ["piel", "piel"] and all(len(p.color) == len(p.verts) for p in partes)
    assert np.isfinite(abrigo.puntos).all() and abrigo.puntos[..., 2].min() >= 0
    assert abrigo.tinte.shape == (len(abrigo.puntos), 3) and abrigo.tinte.min() >= 0 and abrigo.tinte.max() <= 1
    for e in vivo["ojos"]:
        m = np.array(e["marco"])
        local = (abrigo.puntos[:, 0] - m[:3, 3]) @ np.linalg.inv(m[:3, :3]).T
        front = (local[:, 2] > 0.6) & (np.hypot(local[:, 0], local[:, 1]) < 0.35)
        assert not (front & (np.linalg.norm(local, axis=1) < 1.3)).any()
    largo = np.linalg.norm(np.diff(bigotes.puntos, axis=1), axis=2).sum(1)
    assert len(largo) == 30 and largo.max() > 0.04 and bigotes.radio.max() > abrigo.radio.min()


def test_up_close_a_cat_is_its_face():
    far, near = (resolver({"camara": "detalle", **k, "cosas": [{"pieza": "gato"}]}) for k in ({}, {"foco": "gato"}))
    assert near.mira[2] > 0.2 > far.mira[2]
    assert np.linalg.norm(np.subtract(near.ojo, near.mira)) < 0.6 * np.linalg.norm(np.subtract(far.ojo, far.mira))


def test_the_examples_solve_without_notices():
    for k in ("gato", "gato_cara", "gato_gris"):
        assert not revisar(json.loads((RAIZ / f"examples/escenas/{k}.json").read_text(encoding="utf-8"))).avisos, k


def test_what_a_cat_is_not():
    with pytest.raises(Rechazo, match="no se hace de oro"):
        resolver({"cosas": [{"pieza": "gato", "material": "oro"}]})
    with pytest.raises(Rechazo, match="Nada se sostiene sobre «gato»"):
        resolver({"cosas": [{"pieza": "gato"}, {"pieza": "vela", "sobre": "gato"}]})
    with pytest.raises(Rechazo, match="no es una cosa rígida"):
        video.planificar({"cosas": [{"pieza": "gato", "movimiento": "cae"}]})
    assert len(formas.hacer("gato", 0.28)) == 1
