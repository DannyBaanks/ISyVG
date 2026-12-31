"""Liquids that move: they stay where walls hold them, weigh, float things, spill and none is lost."""

import json
import os
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")

from isyvg.escenas import Rechazo, agua, bob, cycles, fisica, formas, resolver, video  # noqa: E402
from isyvg.escenas.escena import proyectar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
VASO, NARANJA = (json.loads((RAIZ / f"examples/escenas/video/{k}.json").read_text(encoding="utf-8")) for k in ("vaso_que_se_vuelca", "naranja_al_agua"))
try:
    fisica._motor()
    HAY = True
except cycles.MotorError:
    HAY = False
rapier = pytest.mark.skipif(not HAY, reason="sin Rapier (isyvg/escenas/motor: bun install)")
CORRE = shutil.which("node") or shutil.which("bun")


def gotas(sale, n):
    return np.fromfile(sale["agua"]["carpeta"] / f"agua_{n:03d}.bin", np.float32).reshape(-1, 3)


def corre(escena, carpeta, segundos, finura=12_000):
    antes = agua.FINURA
    agua.FINURA = {k: (finura, v[1]) for k, v in antes.items()}
    try:
        plan = video.planificar(escena | {"video": {"segundos": segundos, "fps": 24}})
        return (plan, *video.simular(plan, "rapida", carpeta))
    finally:
        agua.FINURA = antes


@pytest.fixture(scope="module")
def vaso(tmp_path_factory):
    return corre(VASO, tmp_path_factory.mktemp("vaso"), 1.5)


@pytest.fixture(scope="module")
def naranja(tmp_path_factory):
    return corre(NARANJA, tmp_path_factory.mktemp("naranja"), 2.0)


# ------------------------------------------------------------- the vessels
@pytest.mark.parametrize("pieza", ["vaso", "taza", "cuenco", "botella"])
def test_the_wall_in_pieces_is_the_wall(pieza):
    p = formas.perfil(pieza, 0.12)
    area = lambda q: abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])) / 2
    trozos = formas.gajos(p)
    assert sum(map(area, trozos)) == pytest.approx(area(p), rel=0.06)
    for q in trozos:                                  # all of them turn left all along
        a, b = np.roll(q, -1, 0) - q, np.roll(q, -2, 0) - np.roll(q, -1, 0)
        assert (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0] >= -1e-9).all()


def test_a_glass_holds_what_a_glass_holds():
    c = resolver({"cosas": [{"pieza": "vaso", "contenido": "agua"}]}).cosas[0]
    assert 1.5e-4 < agua.cabe(c) < 3e-4               # m³: between 150 and 300 ml


# ------------------------------------------------- a drop that flies on its own
@pytest.mark.skipif(not CORRE, reason="sin Node ni Bun")
def test_a_loose_drop_lands_on_things_and_does_not_go_through_them(tmp_path):
    """Far from the rest it is off the grid. It used to go through glass there and leave a wet spot under it."""
    c = resolver({"cosas": [{"pieza": "vaso", "contenido": "agua"}]}).cosas[0]
    (tmp_path / "gota.mjs").write_text("""
import { pathToFileURL } from "node:url";
const { Agua } = await import(pathToFileURL(process.argv[2]).href);
const v3 = ([x, y, z]) => ({ x, y, z }), cero = v3([0, 0, 0]);
const quieto = (p) => ({ rotation: () => ({ x: 0, y: 0, z: 0, w: 1 }), translation: () => v3(p), worldCom: () => v3(p), linvel: () => cero, angvel: () => cero });
const w = new Agua({ liquido: { densidad: 998, tension: 0.072, roce: 1e-6 }, celda: 0.005 }, [
  { id: "vaso", fijo: true, solido: { tipo: "torno", perfil: JSON.parse(process.argv[3]) }, body: quieto([0, 0, 0.06]) },
  { id: "caja", fijo: true, solido: { tipo: "caja", medio: [0.05, 0.05, 0.004] }, body: quieto([0.4, 0, 0.1]) }], 9.81);
w.sirve("vaso", 0.0);
const n = w.np;   // many, so that two far away do not stretch the grid
w.crece(n + 2);
w.x.set([0.4, 0.01, 0.35, 0.7, 0, 0.3], n * 3);
for (let k = 0; k < 160; k++) { w.rapido(); w.empuja(1 / 240, () => []); w.mueve(1 / 240); }
const z = (x0) => { for (let p = 0; p < w.np; p++) if (Math.abs(w.x[p * 3] - x0) < 0.03) return w.x[p * 3 + 2]; };
let bajo = 0;
for (let p = 0; p < w.np; p++) if (w.x[p * 3 + 2] < 0.0085 && Math.abs(w.x[p * 3]) < 0.1) bajo++;
console.log(JSON.stringify({ n, caja: z(0.4), mesa: z(0.7), bajo }));
""", encoding="utf-8")
    p = subprocess.run([CORRE, str(tmp_path / "gota.mjs"), str(fisica.AQUI / "agua.mjs"), json.dumps(formas.perfil("vaso", c.alto).tolist())],
                       capture_output=True, text=True, timeout=120)
    assert not p.returncode, p.stderr
    d = json.loads(p.stdout)
    assert d["n"] > 3000
    assert d["caja"] == pytest.approx(0.104, abs=1.5e-3) and 0 < d["mesa"] < 0.002
    assert d["bajo"] == 0                             # and what is in the glass stays in the glass


# ---------------------------------------------------------------- in a video
@rapier
def test_what_nobody_touches_stays_as_it_is_drawn(tmp_path):
    lejos = {"cosas": [{"pieza": "vaso", "contenido": "agua"}, {"pieza": "naranja", "junto_a": "vaso", "separacion_cm": 25, "movimiento": "cae", "desde_cm": 5}]}
    _, planos, sale, _ = corre(lejos, tmp_path, 0.5)
    assert "agua" not in sale and planos[0].agua is None and planos[0].cosas[0].contenido == "agua"


@rapier
@pytest.mark.parametrize("pieza", ["vaso", "botella", "taza", "cuenco"])
def test_a_vessel_nobody_touches_stands_still(pieza):
    """A glass used to rock on its foot and walk 6 mm in two seconds, and that alone set its water going."""
    plan = video.planificar({"video": {"segundos": 1.5, "fps": 12}, "cosas": [{"pieza": pieza}, {"pieza": "naranja", "junto_a": pieza, "separacion_cm": 25, "movimiento": "cae", "desde_cm": 5}]})
    _, sale, _ = video.simular(plan)
    p = np.array([f["cosas"][pieza]["p"] for f in sale["cuadros"]])
    assert abs(p - p[0]).max() < 3e-4


@rapier
def test_a_glass_that_is_knocked_over_spills(vaso):
    _, planos, sale, notas = vaso
    fin = len(planos) - 1
    q = sale["cuadros"][fin]["cosas"]["vaso"]["q"]
    assert abs(fisica.matriz(q)[2, 2]) < 0.3                              # it lies on its side
    x = gotas(sale, fin)
    assert (x[:, 2] < 0.012).mean() > 0.9 and x[:, 2].min() > 0           # and its water, on the table, not under it
    ancho = np.ptp(np.quantile(x[:, :2], (0.02, 0.98), axis=0), axis=0)
    assert ancho.max() > 0.12                                             # wider than the glass it came from
    assert "VOLCADA" not in {p.codigo for p in notas}                     # that notice was for liquids that could not spill


@rapier
def test_none_is_lost_and_none_goes_through_the_foot_of_the_glass(vaso):
    plan, planos, sale, _ = vaso
    c = plan.plano.cosas[0]
    pie = np.array(c.at[:2])
    n0 = len(gotas(sale, 0))
    for n in range(len(planos)):
        x = gotas(sale, n)
        assert len(x) == n0 and np.isfinite(x).all()
        # It falls away from where it stood: nothing wet is left there.
        assert not ((np.hypot(*(x[:, :2] - pie).T) < 0.03) & (x[:, 2] < 0.006)).any(), f"cuadro {n}"


@rapier
def test_an_orange_floats_and_a_steel_ball_sinks(naranja, tmp_path):
    fondo = lambda sale: sale["cuadros"][-1]["cosas"]
    _, planos, sale, _ = naranja
    alta = fondo(sale)["naranja"]["p"][2]
    acero = NARANJA | {"cosas": [NARANJA["cosas"][0], {"id": "bola", "pieza": "esfera", "material": "acero", "alto_cm": 4, "dentro": "cuenco", "movimiento": "cae", "desde_cm": 8}]}
    _, _, otra, _ = corre(acero, tmp_path, 1.0)
    nivel = np.quantile(gotas(sale, len(planos) - 1)[:, 2], 0.95)
    assert alta > nivel - 0.02                                            # its middle, about where the water ends
    assert fondo(otra)["bola"]["p"][2] < 0.012 + 0.02 + 0.006             # resting on the bottom


@rapier
def test_what_falls_in_splashes_and_the_water_settles(naranja):
    _, planos, sale, _ = naranja
    alto = [np.quantile(gotas(sale, n)[:, 2], 0.999) for n in range(len(planos))]
    assert max(alto) > alto[0] + 0.02 and alto[-1] < alto[0] + 0.02


@rapier
def test_the_same_scene_gives_the_same_water(tmp_path):
    def uno(k):
        (tmp_path / k).mkdir()
        _, planos, sale, _ = corre(VASO, tmp_path / k, 0.5, 6_000)
        return [gotas(sale, n).tobytes() for n in range(len(planos))], [p.agua[1].read_bytes() for p in planos]
    assert uno("a") == uno("b")


@rapier
def test_the_surface_is_where_the_liquid_is(vaso):
    _, planos, sale, _ = vaso
    for n in (0, 8, len(planos) - 1):
        v, f, d = agua.leer(planos[n].agua[1])
        x = gotas(sale, n)
        assert len(f) and f.min() >= 0 and f.max() < len(v)
        m = 3 * sale["agua"]["celda"]
        assert (v.min(0) > x.min(0) - m).all() and (v.max(0) < x.max(0) + m).all() and len(d) < 0.3 * len(x)


@rapier
@pytest.mark.parametrize("escena, codigo", [
    ([{"pieza": "vaso", "contenido": "agua"}, {"pieza": "taza", "contenido": "leche", "junto_a": "vaso", "separacion_cm": 0},
      {"pieza": "esfera", "material": "acero", "junto_a": "vaso", "lado": "izquierda", "movimiento": "cae", "desde_cm": 5, "empuje": "fuerte"}], "DOS_LIQUIDOS"),
    ([{"pieza": "vaso", "contenido": "agua"},
      {"pieza": "esfera", "material": "pelaje", "junto_a": "vaso", "movimiento": "cae", "desde_cm": 5, "empuje": "fuerte"}], "PELO_MOJADO"),
])
def test_what_cannot_be_wet_yet_is_said(escena, codigo, tmp_path):
    with pytest.raises(Rechazo) as e:
        corre({"cosas": escena}, tmp_path, 1.0)
    assert codigo in {p.codigo for p in e.value.problemas}


@rapier
def test_still_water_is_a_mirror(naranja):
    plan, planos, sale, _ = naranja
    v, f, _ = agua.leer(planos[0].agua[1])
    a, b = v[f[:, 2]] - v[f[:, 0]], v[f[:, 3]] - v[f[:, 1]]
    n, c = np.cross(a, b), v[f].mean(1) - [*plan.plano.cosas[0].at[:2], 0]
    arriba = (n[:, 2] > 0) & (np.hypot(c[:, 0], c[:, 1]) < 0.04) & (c[:, 2] > 0.05)
    n = n[arriba]
    assert len(n) > 50 and np.mean(np.hypot(n[:, 0], n[:, 1]) / n[:, 2]) < 0.01


def test_into_a_full_bowl_only_in_a_video():
    quieta = {"cosas": [NARANJA["cosas"][0], {"pieza": "naranja", "dentro": "cuenco"}]}
    with pytest.raises(Rechazo, match="déjala caer"):
        resolver(quieta)
    assert video.planificar(NARANJA).caen


def test_water_that_moves_is_for_blender(monkeypatch, tmp_path):
    monkeypatch.setattr(bob, "encontrar", lambda: pytest.fail("Bob no recibe el agua"))
    monkeypatch.setattr(cycles, "filmar", lambda *a, **k: "blender")
    p = resolver({"cosas": [{"pieza": "vaso"}]})
    assert video.pintar([replace(p, agua=("agua", tmp_path / "piel.bin"))], tmp_path) == "blender"


@rapier
@pytest.mark.skipif(not os.environ.get("ISYVG_FOTO"), reason="pinta de verdad: ISYVG_FOTO=1 (tarda)")
def test_blender_paints_the_spill(vaso, tmp_path, monkeypatch):
    from PIL import Image
    monkeypatch.setattr(cycles, "CALIDAD", {"rapida": ((160, 100), 8)})
    fin = vaso[1][-1]
    lee = lambda p: np.asarray(Image.open(p).convert("RGB"), float)
    pinta = lambda p, k: video.pintar([p], tmp_path / k, "rapida")
    (tmp_path / "moja").mkdir(), (tmp_path / "seco").mkdir()
    (moja,), hecho = pinta(fin, "moja")
    (seco,), _ = pinta(replace(fin, agua=vaso[1][0].agua), "seco")      # same lights, the water still where it began
    dif = abs(lee(moja) - lee(seco)).mean(2)
    v = agua.leer(fin.agua[1])[0]
    x, y = (proyectar(fin, v[v[:, 2] < 0.01], (160, 100))[:, :2].T).astype(int)      # the puddle, in this small picture
    charco = np.zeros_like(dif, bool)
    charco[y.clip(0, 99), x.clip(0, 159)] = True
    assert hecho["motor"] == "blender" and dif[charco].mean() > 3 * dif[~charco].mean() + 1


def hundida(bola, hondo, material="acero"):
    return {"cosas": [{"id": "hondo", "pieza": "cuenco", "alto_cm": hondo, "contenido": "leche"},
                      {"id": "bola", "pieza": "esfera", "material": material, "alto_cm": bola, "dentro": "hondo", "movimiento": "cae", "desde_cm": 20}]}


def test_what_is_too_big_to_sink_in_its_bowl_is_told():
    def dice(*a):
        return [p.dice for p in video._asomadas(video.planificar(hundida(*a)))]
    [p] = dice(8, 7)
    baja, sube = (float(p.split(k)[1].split()[0]) for k in ("alto_cm a ", "«hondo» a "))
    assert not dice(baja, 7) and not dice(8, sube)            # both ways out work
    assert not dice(8, 7, "madera")                           # it floats: nobody expects it covered
    assert [("alto_cm" in q, "sube" in q) for q in dice(20, 13)] == [(True, False)]     # there is no bowl for that one
    seca = hundida(8, 7)
    del seca["cosas"][0]["contenido"]
    assert not video._asomadas(video.planificar(seca))


@rapier
@pytest.mark.parametrize("bola, tapada", [(8, False), (5, True)])
def test_the_notice_says_what_the_liquid_does(bola, tapada, tmp_path):
    _, _, sale, notas = corre(hundida(bola, 7), tmp_path, 1.5)
    fin = sale["cuadros"][-1]["cosas"]
    x = gotas(sale, len(sale["cuadros"]) - 1)
    x = x[np.hypot(*(x[:, :2] - np.array(fin["hondo"]["p"][:2])).T) < 0.07]
    assert (np.quantile(x[:, 2], 0.97) > fin["bola"]["p"][2] + bola / 200) == tapada
    assert ("QUEDA_ASOMADA" in {p.codigo for p in notas}) != tapada
