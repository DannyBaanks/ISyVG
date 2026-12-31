"""The window example: one air pushes the curtain, goes around the cat and moves its fur."""

import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")

import isyvg.escenas  # noqa: E402,F401  (the real package, before gato.py stands in for it)

AQUI = Path(__file__).resolve().parents[1] / "examples/escenas/ventana"
sys.path.insert(0, str(AQUI))
import gato  # noqa: E402
import tela  # noqa: E402
import viento  # noqa: E402

sys.path.remove(str(AQUI))


def hoja(nu=13, nv=21, s=0.03):
    """A flat sheet hung from its top edge."""
    X = np.zeros((nu, nv, 3))
    X[..., 0], X[..., 2] = np.arange(nu)[:, None] * s, 2 - np.arange(nv) * s
    return tela.Tela(nu, nv, s, X)


def estiron(t):
    X = t.x.reshape(t.nu, t.nv, 3)
    return max(np.linalg.norm(np.diff(X, axis=a), axis=-1).max() / t.s - 1 for a in (0, 1))


def sopla(t, cuadros, fuerza):
    for _ in range(cuadros):
        t.paso(1 / 120, np.tile([0.0, fuerza, 0.0], (len(t.x), 1)), 12)
    return t


def test_la_tela_cuelga_y_no_se_estira():
    t = hoja(); arriba = t.x[t.fijo].copy()
    sopla(t, 60, 0.0)
    assert np.array_equal(t.x[t.fijo], arriba)
    assert estiron(t) < 0.04
    assert np.ptp(t.x[:, 1]) < 1e-9          # nothing pushes it sideways


def test_el_viento_la_infla_sin_estirarla():
    t = sopla(hoja(), 60, -1.5)
    assert t.x[:, 1].min() < -0.1
    assert estiron(t) < 0.06


def test_dos_dobleces_no_se_atraviesan():
    """A sheet folded in two layers that are pushed against each other."""
    nu, nv, s = 13, 24, 0.03
    X = np.zeros((nu, nv, 3)); X[..., 0] = np.arange(nu)[:, None] * s
    j = np.arange(nv); X[..., 2] = 2 - np.where(j < 12, j, 23 - j) * s; X[..., 1] = np.where(j < 12, 0.0, 0.06)
    t = tela.Tela(nu, nv, s, X); lado = np.where(np.tile(j, nu) < 12, 1.0, -1.0)[:, None]
    for _ in range(25):
        t.paso(1 / 240, lado * [0.0, 0.6, 0.0] + [0, 0, 0.7], 12)
        assert (t.x.reshape(nu, nv, 3)[:, 14:22, 1].mean() - t.x.reshape(nu, nv, 3)[:, 2:10, 1].mean()) > 0
    a, b = t.cerca()
    assert len(a) and np.linalg.norm(t.x[a] - t.x[b], axis=1).min() > 0.5 * t.grueso


def test_pliegues_gastan_toda_la_tela():
    nu, nv, X = viento.pliegues(-0.68, -0.20, 0.95, 1.5, 0.05, 5)
    assert X.shape == (nu, nv, 3)
    assert np.ptp(X[:, 0, 0]) == pytest.approx(0.48, abs=0.01)
    assert np.linalg.norm(np.diff(X[:, 0], axis=0), axis=1).max() <= 0.05 + 1e-9


def test_repartir_no_pierde_nada():
    a = viento.Cuarto(0.1, 2.0, hilos=1)
    p = np.random.default_rng(1).uniform(a.lo + 0.2, a.lo + (np.array(a.n) - 3) * a.h, (50, 3)); m = np.random.default_rng(2).random((50, 2))
    assert viento.reparte(a, p, m).sum((0, 1, 2)) == pytest.approx(m.sum(0), rel=1e-5)


@pytest.fixture(scope="module")
def cuerpo():
    return gato.cuerpo()


def test_el_viento_entra_por_el_hueco_y_rodea_al_gato(cuerpo):
    a = viento.Cuarto(0.1, 2.5, hilos=1, gato=cuerpo)
    libre = viento.Cuarto(0.1, 2.5, hilos=1)
    for _ in range(100):
        a.paso(1 / 40)
    lee = lambda *p: a._lee(a.c.reshape(-1, 4), ((np.array([p]) - a.lo) / a.h).astype(np.float32))[0, :3]
    assert lee(0.15, 0.15, 1.6)[1] < -0.3                              # it comes in from the street
    assert abs(lee(-0.9, 0.15, 1.4)[1]) < 0.1                          # and not through the wall
    assert (a.solido - libre.solido).max() > 0.5                       # the cat is in the way


def test_el_gato_cabe_en_el_alfeizar(cuerpo):
    lo, hi = cuerpo.centro - cuerpo.medio, cuerpo.centro + cuerpo.medio
    assert viento.VX[0] < lo[0] and hi[0] < viento.VX[1]
    assert hi[2] < viento.VZ[1]
    d, _ = cuerpo.lejos(np.array([cuerpo.centro, cuerpo.centro + [0, 0, 1.0]]))
    assert d[0] < 0 < d[1]


def test_la_misma_tela_dos_veces():
    a, b = (sopla(hoja(), 10, -1.0).x for _ in range(2))
    assert np.array_equal(a, b)
