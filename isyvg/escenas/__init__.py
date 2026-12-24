"""Scenes with matter, light and a camera, drawn to pixels.

    from isyvg.escenas import revisar, foto
    foto({"escena": "cafe", "cosas": [{"pieza": "taza", "contenido": "cafe"}]}, "cafe.png")

The pen (isyvg.core) stays as it is; here it is one more material: a drawing
goes inside a frame that stands on the table. See docs/escenas/DISENO.md.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .escena import Plano, Problema, Rechazo, resolver
from .fallos import Corrida, recuerdo


@dataclass
class Informe:
    plano: Plano
    cosas: list[dict]
    avisos: list[Problema]
    foto: Path | None = None
    motor: dict = field(default_factory=dict)


def _con_memoria(problemas):
    for p in problemas:
        if again := recuerdo(p.huella):
            p.dice += f". {again}"


def _correr(que, raw, salida=None, calidad="normal", hilos=None, nombre=None):
    from . import cycles, revision

    run = Corrida(que, raw, nombre)
    try:
        with run:
            if isinstance(raw, Path):
                raw = _leer(raw, run)
            run.fase("resolver")
            plano = resolver(raw)
            run.fase("revisar")
            owner, filas = revision.mirar(plano)
            notas = revision.avisos(plano, owner, filas)
            run.extra["cosas"] = filas
            run.fallos(notas)
            out = Informe(plano, filas, notas)
            if que == "foto":
                run.fase("pintar")
                out.foto = Path(salida)
                out.motor = run.extra["motor"] = cycles.tirar(plano, out.foto, calidad, hilos)
                run.fase("medir")
                import numpy as np
                from PIL import Image
                seen = {p.huella for p in notas}
                more = [p for p in revision.avisos(plano, owner, filas, np.asarray(Image.open(out.foto).convert("RGB"))) if p.huella not in seen]
                run.fallos(more)
                out.avisos = notas + more
    except Rechazo as e:
        _con_memoria(e.problemas)
        raise Rechazo(e.problemas) from None
    _con_memoria(out.avisos)
    return out


def _leer(path, run):
    run.clave = str(path.resolve())
    text = path.read_text(encoding="utf-8")
    try:
        raw = json.loads(text)
    except ValueError as e:
        # Keep the text only if it was meant to be a scene: it could be any file.
        run.raw = {"texto": text} if '"cosas"' in text else {"texto": None, "bytes": len(text)}
        raise Rechazo([Problema("JSON_ROTO", f"renglón {e.lineno}", f"{e.msg}, columna {e.colno}", f"JSON_ROTO:{e.msg.split(':')[0][:40]}")]) from None
    if isinstance(raw, dict):
        raw.setdefault("escena", "".join(c if c.isalnum() and c.isascii() else "_" for c in path.stem.lower()).strip("_") or "escena")
        run.nombre = raw["escena"] if isinstance(raw["escena"], str) else None
    run.raw = raw
    return raw


def revisar(raw, **kw) -> Informe:
    """Solve and look, without drawing. About a second."""
    return _correr("revisar", raw, **kw)


def foto(raw, salida, calidad="normal", **kw) -> Informe:
    """Solve, look, draw to a PNG and measure the real pixels."""
    return _correr("foto", raw, salida, calidad, **kw)


__all__ = ["Informe", "Plano", "Problema", "Rechazo", "foto", "resolver", "revisar"]
