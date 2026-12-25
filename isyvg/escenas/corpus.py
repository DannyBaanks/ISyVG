"""The corpus: scenes that failed, kept so they can be run again.

Two shelves with the same shape. `corpus/*.json` travels with the repository.
The local shelf is not a copy: it is read from what fallos.py recorded, one
case per kind of failure, so it grows by itself. Moving a local case into the
repository is a person's decision, because repositories here are public.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from . import fallos, revision
from .escena import Rechazo, resolver

AQUI = Path(__file__).with_name("corpus")
SIN_FOTO = ("resolver", "revisar")


def casos_repo():
    for p in sorted(AQUI.glob("*.json")):
        yield json.loads(p.read_text(encoding="utf-8")) | {"origen": "repo", "archivo": p.name}


def casos_locales():
    """One case per failure this computer has seen, with its first example."""
    idx = {h: e for h, e in fallos.indice().items() if not h.startswith("_")}
    want = {e["ejemplo"]: [] for e in idx.values()}
    for h, e in idx.items():
        want[e["ejemplo"]].append(h)
    known = {h for c in casos_repo() for h in c["espera"]}
    for rec in fallos.crudo():
        for h in want.get(rec["run"], ()):
            if h.startswith("MOTOR:"):
                continue  # about this computer, not about the scene
            if h not in known and isinstance(rec.get("cruda"), dict) and "cosas" in rec["cruda"]:
                yield {"caso": re.sub(r"\W+", "-", h).strip("-").lower()[:60], "espera": [h], "fase": idx[h]["fase"], "veces": idx[h]["veces"],
                       "curas": idx[h]["curas"], "escena": rec["cruda"], "origen": "local"}


def correr(caso):
    """Every failure kind the scene gives today, without drawing."""
    if "video" in caso["escena"]:
        from .video import planificar
        try:
            planificar(caso["escena"])
        except Rechazo as e:
            return {p.huella for p in e.problemas}
        return set()
    try:
        plano = resolver(caso["escena"])
    except Rechazo as e:
        return {p.huella for p in e.problemas}
    owner, filas = revision.mirar(plano)
    return {p.huella for p in revision.avisos(plano, owner, filas)}


def _con_motor(caso, motor):
    """Paint the case with a real engine; DENY cases never reach it."""
    from . import foto
    try:
        resolver(caso["escena"])
    except Rechazo as e:
        return {p.huella for p in e.problemas}
    antes = os.environ.get("ISYVG_FALLOS")
    os.environ["ISYVG_FALLOS"] = "no"  # the corpus is not a failure to record
    try:
        with tempfile.TemporaryDirectory(prefix="isyvg-corpus-") as tmp:
            r = foto(caso["escena"], Path(tmp) / "foto.png", "rapida", motor=motor)
    finally:
        if antes is None:
            os.environ.pop("ISYVG_FALLOS", None)
        else:
            os.environ["ISYVG_FALLOS"] = antes
    return {p.huella for p in r.avisos if p.codigo != "MOTOR"}


def probar(casos, motor=None):
    """(case, verdict): igual, cambio (what it gives now differs) or con_foto.

    With motor ("bob", "blender", "auto") every case that reaches a
    picture is really painted and measured, including fase "medir".
    """
    for c in casos:
        if c.get("fase", "resolver") not in SIN_FOTO and (motor is None or "video" in c["escena"]):
            yield c, "con_foto", set()
            continue
        got = _con_motor(c, motor) if motor and "video" not in c["escena"] else correr(c)
        want = set(c["espera"])
        same = want <= got if c["origen"] == "local" else want == got
        yield c, "igual" if same else "cambio", got


def publicar(huella, por_que):
    """Copy a local case into the repository's shelf."""
    case = next((c for c in casos_locales() if c["espera"] == [huella]), None)
    if case is None:
        raise KeyError(f"No hay un caso local con la huella «{huella}»")
    path = AQUI / f"{case['caso']}.json"
    data = {"caso": case["caso"], "por_que": por_que, "fase": case["fase"], "espera": sorted(correr(case)) if case["fase"] in SIN_FOTO else case["espera"], "escena": case["escena"]}
    with path.open("x", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    return path
