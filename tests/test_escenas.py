"""Scenes: the vocabulary holds, the corpus replays, and failures record themselves."""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")

from isyvg.escenas import Rechazo, corpus, fallos, foto, resolver, revisar  # noqa: E402
from isyvg.escenas import __main__ as cli, formas, vocabulario as v  # noqa: E402
from isyvg.escenas.escena import limpio  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
BIEN = {"escena": "cafe", "cosas": [{"pieza": "taza", "material": "ceramica", "contenido": "cafe"}, {"pieza": "vela"}]}


def mal(**k):
    return {"escena": "cafe", "cosas": [{"pieza": "taza", **k}, {"pieza": "vela"}]}


@pytest.fixture
def libro(tmp_path, monkeypatch):
    monkeypatch.setenv("ISYVG_FALLOS", str(tmp_path / "fallos"))
    return tmp_path / "fallos"


# ------------------------------------------------------------- vocabulary
@pytest.mark.parametrize("pieza", v.PIEZAS)
def test_every_piece_stands_on_the_table_at_the_height_asked(pieza):
    usual, low, high = v.PIEZAS[pieza]["alto"]
    for cm in (low, usual, high):
        for fine in (False, True):
            body = [p for p in formas.hacer(pieza, cm / 100, fine) if p.papel not in ("flama", "mecha", "rabito")]
            z = np.concatenate([p.verts[:, 2] for p in body])
            assert abs(z.min()) < 1e-4 and abs(z.max() - cm / 100) < 1e-6
            assert all(np.isfinite(p.verts).all() and p.caras.max() < len(p.verts) for p in body)


@pytest.mark.parametrize("pieza", v.PIEZAS)
def test_every_allowed_material_solves_and_is_seen(pieza):
    for m in v.PIEZAS[pieza]["va"] or (None,):
        r = revisar({"cosas": [{"pieza": pieza, **({"material": m} if m else {})}]})
        assert r.cosas[0]["visible"] == 1 and [a.codigo for a in r.avisos] == ["SIN_DIBUJO"] * (pieza == "cuadro")


@pytest.mark.parametrize("camara", v.CAMARAS)
def test_every_camera_keeps_the_scene_in_frame(camara):
    r = revisar({"camara": camara, "cosas": [{"pieza": "botella"}, {"pieza": "plato"}, {"pieza": "taza", "sobre": "plato"}, {"pieza": "naranja"}]})
    assert all(c["fuera"] == 0 for c in r.cosas)


def test_things_without_a_place_never_overlap():
    p = resolver({"cosas": [{"pieza": k} for k in v.PIEZAS]})
    from isyvg.escenas.escena import _chocan
    assert not [(a.id, b.id) for i, a in enumerate(p.cosas) for b in p.cosas[:i] if _chocan(a.casco, b.casco)]


def test_same_scene_same_plan():
    a, b = resolver(BIEN), resolver(json.loads(json.dumps(BIEN)))
    assert (a.ojo, a.apertura, [c.at for c in a.cosas]) == (b.ojo, b.apertura, [c.at for c in b.cosas])


# ------------------------------------------------------ what the exam taught
def test_the_guide_only_teaches_things_that_work():
    for text in (cli.SOLA, cli.EJEMPLO):
        assert not revisar(json.loads(text)).avisos and text in cli.palabras()
    assert len(json.loads(cli.SOLA)["cosas"]) == 1
    for k, cm in cli.ANCHOS.items():
        real = np.concatenate([p.verts for p in formas.hacer(k, v.PIEZAS[k]["alto"][0] / 100)])
        assert abs(np.ptp(real[:, :2], axis=0).max() * 100 - cm) < 0.6, k
    from isyvg.core import run
    pen = [line.strip().split(":  ")[-1] for line in cli.PLUMA.splitlines() if " / CLOSE" in line]
    assert len(pen) == 2
    for line in pen:
        [path] = run("CANVAS 200 160\n" + line.replace(" / ", "\n")).state.paths
        assert path.closed
    assert all(f in cli.palabras() for f in (*v.CAMPOS_ESCENA, *v.CAMPOS_COSA, *v.PIEZAS, *v.LADOS))


def test_a_place_can_be_named_by_its_description():
    for said in ("fondo continuo claro", "fondo_continuo_claro", "Fondo continuo claro, sin orilla"):
        assert resolver({"lugar": said, "cosas": [{"pieza": "vaso"}]}).lugar == "estudio"
    assert resolver({"lugar": "fondo continuo oscuro", "cosas": [{"pieza": "taza"}]}).lugar == "estudio_oscuro"
    with pytest.raises(Rechazo):
        resolver({"lugar": "fondo", "cosas": [{"pieza": "vaso"}]})


def test_any_title_is_a_good_name():
    assert limpio("Desayuno de Domingo ☀") == "desayuno_de_domingo" and limpio("2 cafés / niño") == "cafes_nino"
    assert limpio("") == limpio(7) == limpio("¿?") == "sin_nombre" and len(limpio("a" * 90)) == 32
    assert resolver({**BIEN, "escena": "Cena para dos"}).nombre == "cena_para_dos"


def test_round_things_rest_inside_a_bowl_without_touching_it():
    for n, cm in ((1, 8), (2, 8), (3, 8), (4, 10), (5, 11)):
        p = resolver({"cosas": [{"id": "hondo", "pieza": "cuenco", "alto_cm": cm}, *[{"pieza": "naranja", "dentro": "hondo"}] * n]})
        bowl, balls = p.cosas[0], p.cosas[1:]
        wall = formas.hacer("cuenco", bowl.alto)[0].verts + np.array(bowl.at)
        mid = [np.array([*c.casco.mean(0), c.at[2] + c.alto / 2]) for c in balls]
        r = max(balls[0].alto, np.ptp(balls[0].casco[:, 0])) / 2
        for i in range(n):
            gap = np.linalg.norm(wall - mid[i], axis=1).min() - r
            assert -1e-4 < gap < 0.004, (n, i, gap)          # it rests: neither sunk nor floating
            assert all(np.linalg.norm(mid[i] - m) > 2 * r - 1e-4 for m in mid[:i])


def test_what_does_not_go_in_a_bowl_is_told_what_does():
    bowl = {"id": "hondo", "pieza": "cuenco"}
    for scene, code in (([bowl, {"pieza": "taza", "dentro": "hondo"}], "NO_VA_DENTRO:taza"), ([{"id": "p", "pieza": "plato"}, {"pieza": "naranja", "dentro": "p"}], "NO_ES_HONDO:plato"),
                        ([bowl | {"contenido": "te"}, {"pieza": "naranja", "dentro": "hondo"}], "NO_VA_DENTRO:lleno"), ([bowl, *[{"pieza": "naranja", "dentro": "hondo"}] * 6], "NO_CABE_DENTRO:6")):
        with pytest.raises(Rechazo) as e:
            resolver({"cosas": scene})
        assert {p.huella for p in e.value.problemas} == {code}
    with pytest.raises(Rechazo, match="alto_cm 9") as e:
        resolver({"cosas": [bowl, *[{"pieza": "naranja", "dentro": "hondo"}] * 5]})
    assert len(e.value.problemas) == 1


def test_a_drawing_failure_keeps_the_word_and_says_how():
    for body, print_, way in (("CIRCLE 50 50 20", "DIBUJO:UNKNOWN_OP:CIRCLE", "cuatro CURVE"), ("LINE 1 1 5 5", "DIBUJO:BAD_ARITY:LINE", "LINE x y"), ("MOVE (5,5) 1", "DIBUJO:BAD_NUMBER", "sin comas")):
        with pytest.raises(Rechazo, match=way) as e:
            resolver({"cosas": [{"pieza": "cuadro", "dibujo": "CANVAS 100 100\n" + body}]})
        assert e.value.problemas[0].huella == print_


def test_a_cure_never_carries_text_from_another_scene(libro):
    bad = {"escena": "a", "cosas": [{"pieza": "cuadro", "dibujo": "CANVAS 100 100\nCIRCLE 1 1 1"}, {"pieza": "vela"}]}
    with pytest.raises(Rechazo):
        revisar(bad)
    good = json.loads(json.dumps(bad))
    good["cosas"][0]["dibujo"] = "CANVAS 100 100\nMOVE 5 5\nLINE 90 90"
    revisar(good)
    assert "dibujo → " in list(fallos.crudo())[-1]["curas"][0]["receta"]       # the raw log keeps it
    with pytest.raises(Rechazo) as e:
        revisar({**bad, "escena": "b"})
    assert "antes se arregló" not in str(e.value)
    assert fallos._sirve("en_cm → [3, 4]; color → rojo; escena → x; quitar giro") == "cambiar en_cm; color → rojo; quitar giro"


def test_an_empty_table_between_things_is_noticed():
    near, far = ({"camara": "cenital", "cosas": [{"id": "p", "pieza": "plato"}, {"pieza": "taza", "junto_a": "p", "separacion_cm": cm}]} for cm in (4, 18))
    assert not revisar(near).avisos
    assert [a.huella for a in revisar(far).avisos] == ["DISPERSA:cenital"]


# ----------------------------------------------------------------- corpus
@pytest.mark.parametrize("caso", list(corpus.casos_repo()), ids=lambda c: c["caso"])
def test_corpus(caso):
    _, verdict, got = next(corpus.probar([caso]))
    if verdict == "con_foto":
        pytest.skip("necesita pintar: python3 -m isyvg.escenas foto")
    assert verdict == "igual", got


# ------------------------------------------------- failures record themselves
def test_a_rejection_is_on_disk_before_the_agent_hears_of_it(libro):
    with pytest.raises(Rechazo):
        revisar(mal(material="porcelana"))
    [rec] = fallos.crudo()
    assert rec["fin"] == "rechazada" and rec["fallos"][0]["huella"] == "MATERIAL_DESCONOCIDO:porcelana"
    assert rec["cruda"] == mal(material="porcelana")  # raw, as it came
    assert not list((libro / "abierto").iterdir())
    assert oct((libro / "crudo").stat().st_mode)[-3:] == "700"


def test_the_fix_becomes_the_cure_and_is_offered_next_time(libro):
    with pytest.raises(Rechazo):
        revisar(mal(material="porcelana"))
    revisar(mal(material="ceramica"))
    [cura] = list(fallos.crudo())[-1]["curas"]
    assert cura["cambio"] == [["taza", "material", "porcelana", "ceramica"]] and cura["directa"]
    with pytest.raises(Rechazo, match="antes se arregló con: material → ceramica"):
        revisar({**mal(material="porcelana"), "escena": "otra"})


def test_failing_earlier_or_another_scene_is_not_a_cure(libro):
    behind = {"escena": "cafe", "cosas": [{"pieza": "cuadro", "en_cm": [0, 0]}, {"pieza": "vela", "alto_cm": 6, "en_cm": [0, 20]}]}
    assert revisar(behind).avisos
    broken = json.loads(json.dumps(behind))
    broken["cosas"][0]["material"] = "porcelana"
    with pytest.raises(Rechazo):
        revisar(broken)              # never got as far as looking
    revisar({"escena": "cafe", "cosas": [{"pieza": "plato"}, {"pieza": "naranja"}]})  # same name, other scene
    assert not [c for r in fallos.crudo() for c in r["curas"] if c["huella"].startswith("TAPADA")]


def test_an_internal_crash_is_recorded_too(libro, monkeypatch):
    from isyvg.escenas import revision
    monkeypatch.setattr(revision, "mirar", lambda p: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        revisar(BIEN)
    [rec] = fallos.crudo()
    assert rec["fin"] == "revento" and rec["fase"] == "revisar" and rec["fallos"][0]["codigo"] == "ZeroDivisionError"


def test_a_killed_run_is_found_by_the_next_one(libro):
    code = "import time\nfrom isyvg.escenas import revision, revisar\nrevision.mirar = lambda p: (print('ya', flush=True), time.sleep(60))\n" + f"revisar({BIEN!r})"
    p = subprocess.Popen([sys.executable, "-c", code], cwd=RAIZ, stdout=subprocess.PIPE, env={k: x for k, x in os.environ.items() if k != "PYTEST_CURRENT_TEST"})
    assert p.stdout.readline().strip() == b"ya"
    revisar(BIEN)
    assert [r["fin"] for r in fallos.crudo()] == ["bien"]  # still alive: nothing to say
    p.send_signal(signal.SIGKILL)
    p.wait()
    revisar(BIEN)
    dead = [r for r in fallos.crudo() if r["fin"] == "murio"]
    assert len(dead) == 1 and dead[0]["cruda"] == BIEN


def test_many_agents_at_once_lose_nothing(libro):
    code = "from isyvg.escenas import revisar, Rechazo\nfor i in range(8):\n  try: revisar({'escena': 'x', 'cosas': [{'pieza': 'nave'}]})\n  except Rechazo: pass"
    ps = [subprocess.Popen([sys.executable, "-c", code], cwd=RAIZ, env={k: x for k, x in os.environ.items() if k != "PYTEST_CURRENT_TEST"}) for _ in range(4)]
    assert all(p.wait(60) == 0 for p in ps)
    assert len(list(fallos.crudo())) == 32 and fallos.indice()["PIEZA_DESCONOCIDA:nave"]["veces"] == 32
    before = fallos.indice()
    assert fallos.rehacer() == before  # the index holds nothing the raw lines do not


def test_a_broken_notebook_never_breaks_the_work(tmp_path, monkeypatch, capsys):
    (tmp_path / "archivo").write_text("no soy carpeta")
    monkeypatch.setenv("ISYVG_FALLOS", str(tmp_path / "archivo"))
    assert revisar(BIEN).cosas
    assert "no pude anotar" in capsys.readouterr().err


def test_a_file_that_was_never_a_scene_is_not_copied(libro, tmp_path):
    (tmp_path / "secreto.json").write_text("CLAVE=abc123")
    with pytest.raises(Rechazo):
        revisar(tmp_path / "secreto.json")
    assert "abc123" not in "".join(p.read_text() for p in libro.rglob("*") if p.is_file())


def test_local_failures_become_cases_by_themselves(libro):
    with pytest.raises(Rechazo):
        revisar(mal(material="porcelain"))
    [case] = [c for c in corpus.casos_locales()]
    assert case["espera"] == ["MATERIAL_DESCONOCIDO:porcelain"]
    assert next(corpus.probar([case]))[1] == "igual"


def test_tests_do_not_write_in_the_real_notebook(monkeypatch):
    monkeypatch.delenv("ISYVG_FALLOS", raising=False)
    assert fallos.carpeta() is None


# ---------------------------------------------------------------- picture
def test_without_blender_it_says_so_and_records_it(libro, tmp_path, monkeypatch):
    monkeypatch.setenv("ISYVG_BLENDER", str(tmp_path / "nada"))
    with pytest.raises((RuntimeError, OSError)):
        foto(BIEN, tmp_path / "x.png", motor="blender")
    assert not (tmp_path / "x.png").exists() and [*fallos.crudo()][0]["fase"] == "pintar"


@pytest.mark.skipif(not os.environ.get("ISYVG_FOTO"), reason="pinta de verdad: ISYVG_FOTO=1 (tarda)")
def test_picture_repeats_to_the_byte(tmp_path):
    t = time.time()
    for n in "ab":
        foto(BIEN, tmp_path / f"{n}.png", "rapida")
    assert (tmp_path / "a.png").read_bytes() == (tmp_path / "b.png").read_bytes(), time.time() - t


# ------------------------------------------------------ what is not here
def test_what_is_missing_is_said_and_the_rest_is_solved(tmp_path, capsys):
    assert resolver({"cosas": [{"pieza": "taza"}]}).no_tengo == ()
    for said in (["un paraguas "], "un paraguas"):
        assert resolver({"cosas": [{"pieza": "taza"}], "no_tengo": said}).no_tengo == ("un paraguas",)
    (tmp_path / "a.json").write_text('{"cosas": [{"pieza": "taza"}], "no_tengo": ["un paraguas"]}', encoding="utf-8")
    assert cli.main(["revisar", str(tmp_path / "a.json")]) == 0
    assert "FALTA un paraguas" in capsys.readouterr().out
    assert '"no_tengo": ["un paraguas"]' in cli.palabras()


@pytest.mark.parametrize("raw, codigo, dice", [
    ({"cosas": [], "no_tengo": ["una silla"]}, "NADA_QUE_PINTAR", "una silla"),
    ({"cosas": []}, "SIN_COSAS", "al menos una"),
    ({"cosas": [{"pieza": "paraguas_rojo"}]}, "PIEZA_DESCONOCIDA", '"no_tengo": ["paraguas rojo"]'),
    ({"cosas": [{"pieza": "taza"}], "no_tengo": [3]}, "NO_TENGO", "lista"),
    ({"cosas": [{"pieza": "taza"}], "no_tengo": [" "]}, "NO_TENGO", "lista"),
])
def test_what_is_missing_never_becomes_something_else(raw, codigo, dice):
    with pytest.raises(Rechazo) as e:
        resolver(raw)
    [p] = e.value.problemas
    assert p.codigo == codigo and dice in p.dice


def test_a_near_miss_gets_the_name_and_not_the_notice():
    with pytest.raises(Rechazo) as e:
        resolver({"cosas": [{"pieza": "tasa"}]})
    assert "«taza»" in str(e.value) and "no_tengo" not in str(e.value)


def test_a_cube_is_a_box():
    a, b = (resolver({"cosas": [{"pieza": k, "alto_cm": 9}, {"pieza": "esfera", "alto_cm": 5, "sobre": k}]}) for k in ("cubo", "caja"))
    assert [(c.pieza, c.alto, c.at, c.material) for c in a.cosas] == [(c.pieza, c.alto, c.at, c.material) for c in b.cosas]
    assert [c.id for c in a.cosas] == ["cubo", "esfera"]      # it is called what it was asked for
    assert "«cubo»" in cli.palabras() and not set(v.IGUALES) & set(v.PIEZAS) and set(v.IGUALES.values()) <= set(v.PIEZAS)
