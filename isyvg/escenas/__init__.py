"""Scenes with matter, light and a camera, drawn to pixels.

    from isyvg.escenas import revisar, foto
    foto({"escena": "cafe", "cosas": [{"pieza": "taza", "contenido": "cafe"}]}, "cafe.png")

The pen (isyvg.core) stays as it is; here it is one more material: a drawing
goes inside a frame that stands on the table. See docs/escenas/DISENO.md.

Engines: with motor="auto", the default, Bob paints the quick pictures
(calidad="rapida") and Blender (Cycles) the final ones, because Bob is much
faster but its colors differ. "bob" and "blender" force one. ISYVG_MOTOR sets
the default and ISYVG_BOB the Bob binary path. If Bob cannot paint a quick
picture Blender does, always with a MOTOR notice that is also recorded. Hair
is always Blender's: Bob has no way to take strands that are already solved.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from .escena import Plano, Problema, Rechazo, resolver
from .fallos import Corrida, recuerdo

MOTORES = ("auto", "bob", "blender")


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


def _motor(motor):
    motor = (motor or os.environ.get("ISYVG_MOTOR") or "auto").lower()
    if motor not in MOTORES:
        raise ValueError(f"motor debe ser auto, bob o blender, no {motor!r}")
    return motor


def _pintar(plano, salida, calidad, hilos, motor):
    """Bob for quick pictures, Blender for the rest. Returns (engine report, notices)."""
    from . import bob, cycles, nubes
    from .cycles import MotorError
    peludas = [c.id for c in plano.cosas if c.pelo]
    if peludas and motor == "bob":
        raise MotorError("BOB_SIN_PELO", f"Bob no recibe hebras ya resueltas y «{peludas[0]}» lleva pelaje. Usa --motor blender o auto")
    flota = nubes.hay(plano)
    if flota and motor == "bob":
        raise MotorError("BOB_SIN_HUMO", "Bob no recibe el humo, el vapor ni la niebla de esta escena. Usa --motor blender o auto")
    if motor == "blender" or peludas or flota or (motor == "auto" and calidad != "rapida"):
        return cycles.tirar(plano, salida, calidad, hilos) | {"motor": "blender"}, []
    if motor == "bob":
        # Explicit means explicit: no binary, actionable error, no paint.
        return bob.tirar(plano, salida, calidad, hilos), []
    if not bob.encontrar():
        aviso = Problema("MOTOR", "motor",
                         "No hay binario de Bob: pintó Blender, que tarda más. "
                         + bob.INSTALAR, "MOTOR:sin_bob")
        return cycles.tirar(plano, salida, calidad, hilos) | {"motor": "blender"}, [aviso]
    try:
        return bob.tirar(plano, salida, calidad, hilos), []
    except MotorError as e:
        aviso = Problema("MOTOR", "motor",
                         f"Bob falló ({e.codigo}: {e.dice}); pintó Blender, el motor de respaldo",
                         f"MOTOR:bob_fallo:{e.codigo}")
        return cycles.tirar(plano, salida, calidad, hilos) | {"motor": "blender"}, [aviso]


def _tapada_bob(plano, filas, motor_info, avisos):
    """TAPADA from Bob's own visibility count, when revision missed it."""
    vis = motor_info.get("visibilidad") or {}
    if not vis:
        return []
    from . import revision
    w, h = motor_info["tamano"]
    escala = (w * h) / (revision.W * revision.H)
    ya = {p.huella for p in avisos}
    out = []
    for n, f in enumerate(filas, 1):
        px = vis.get(f["id"], {}).get("pixeles", 0)
        share = px / max(1, f["solo"] * escala)
        f["visible_bob"] = round(share, 3)
        huella = f"TAPADA:{f['pieza']}:{plano.camara}"
        if share < 0.15 and huella not in ya:
            out.append(Problema("TAPADA", f"cosas[{n - 1}]",
                                f"De «{f['id']}» se ve {share:.0%} según Bob. "
                                "Muévela a un lado, ponla delante", huella))
    return out


def _correr(que, raw, salida=None, calidad="normal", hilos=None, nombre=None, motor=None):
    from . import revision
    motor = _motor(motor)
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
                out.motor, motor_avisos = _pintar(plano, out.foto, calidad, hilos, motor)
                run.extra["motor"] = out.motor  # the notebook records who painted
                run.fallos(motor_avisos)
                notas = notas + motor_avisos
                out.avisos = notas
                run.fase("medir")
                import numpy as np
                from PIL import Image
                seen = {p.huella for p in notas}
                more = [p for p in revision.avisos(plano, owner, filas, np.asarray(Image.open(out.foto).convert("RGB"))) if p.huella not in seen]
                more += _tapada_bob(plano, filas, out.motor, notas + more)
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


def foto(raw, salida, calidad="normal", motor=None, **kw) -> Informe:
    """Solve, look, draw to a PNG and measure the real pixels.

    motor: "auto" (Bob for calidad="rapida", Blender for the rest), "bob" or
    "blender".
    """
    return _correr("foto", raw, salida, calidad, motor=motor, **kw)


__all__ = ["Informe", "MOTORES", "Plano", "Problema", "Rechazo", "foto", "resolver", "revisar"]
