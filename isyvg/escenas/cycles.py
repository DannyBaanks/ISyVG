"""The way out to pixels: hands a solved scene to Blender's Cycles, on the CPU.

One adapter, one job. Another engine only needs the same two inputs (plano +
meshes) and the same output (a PNG), so the vocabulary never depends on it.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from . import animal, pelo
from .escena import malla
from .formas import Parte
from .vocabulario import COLORES, EXPO_LUGAR, LUCES, MATERIALES

DENTRO = Path(__file__).with_name("cycles_dentro.py")
CALIDAD = {"rapida": ((640, 400), 48), "normal": ((960, 600), 128), "fina": ((1600, 1000), 384)}


class MotorError(RuntimeError):
    def __init__(self, codigo, dice):
        self.codigo, self.dice = codigo, dice
        super().__init__(f"{codigo}: {dice}")


def _lamina(programa: str, path: Path):
    """An ISyVG drawing becomes the print inside a frame: the pen as ink."""
    from ..svg import render_svg
    from ..core import run
    st = run(programa).state
    svg = render_svg(st)
    try:
        import ctypes
        rsvg, cairo, gobj = (ctypes.CDLL(n) for n in ("librsvg-2.so.2", "libcairo.so.2", "libgobject-2.0.so.0"))
    except OSError as e:
        raise MotorError("SIN_LIBRSVG", f"Para poner un dibujo en un cuadro hace falta librsvg: {e}") from None
    ptr, dbl = ctypes.c_void_p, ctypes.c_double
    for lib, name, ret, args in ((rsvg, "rsvg_handle_new_from_data", ptr, (ctypes.c_char_p, ctypes.c_size_t, ptr)),
                                 (rsvg, "rsvg_handle_render_document", ctypes.c_int, (ptr, ptr, ptr, ptr)),
                                 (cairo, "cairo_image_surface_create_for_data", ptr, (ptr, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int)),
                                 (cairo, "cairo_create", ptr, (ptr,)), (cairo, "cairo_destroy", None, (ptr,)),
                                 (cairo, "cairo_surface_destroy", None, (ptr,)), (gobj, "g_object_unref", None, (ptr,))):
        f = getattr(lib, name)
        f.restype, f.argtypes = ret, args
    k = 1400 / max(st.width, st.height)
    w, h = round(st.width * k), round(st.height * k)
    raw = np.full((h, w, 4), 236, np.uint8)
    surface = cairo.cairo_image_surface_create_for_data(raw.ctypes.data, 0, w, h, w * 4)
    ctx = cairo.cairo_create(surface)
    doc = rsvg.rsvg_handle_new_from_data(svg, len(svg), None)
    ok = doc and rsvg.rsvg_handle_render_document(doc, ctx, (dbl * 4)(0, 0, w, h), None)
    if doc:
        gobj.g_object_unref(doc)
    cairo.cairo_destroy(ctx)
    cairo.cairo_surface_destroy(surface)
    if not ok:
        raise MotorError("DIBUJO_NO_SALE", "librsvg no pudo pintar el dibujo")
    # The print keeps the drawing's shape on a paper mat of the frame's shape.
    art = Image.fromarray(raw[:, :, 2::-1].copy())
    W, H = 1200, 1536
    mat = Image.new("RGB", (W, H), (233, 228, 217))
    art.thumbnail((W - 170, H - 200), Image.LANCZOS)
    mat.paste(art, ((W - art.width) // 2, (H - art.height) // 2))
    mat.save(path)


def _hijo():
    os.nice(10)  # the person is using this computer
    if sys.platform == "linux":
        import ctypes
        ctypes.CDLL(None).prctl(1, signal.SIGKILL)  # if we die, Blender goes too


def _blender():
    exe = os.environ.get("ISYVG_BLENDER") or shutil.which("blender")
    if not exe:
        raise MotorError("SIN_BLENDER", "No encuentro Blender. Instálalo o pon su ruta en ISYVG_BLENDER; la revisión sigue funcionando sin él")
    return exe


def pixel_en(plano, cosa, size):
    """Metres that one pixel covers where the thing is."""
    d = np.linalg.norm(np.array(plano.ojo) - np.array([*cosa.casco.mean(0), cosa.at[2] + cosa.alto / 2]))
    return float(d * 36 / plano.lente / size[0])


def vestir(cosa, partes, pixel):
    """Skin and strands of a furry thing: together they fill the size it asked for."""
    suelo = cosa.at[2]
    pieles, hondo = pelo.bajo_el_pelo([(p.verts, p.caras) for p in partes], cosa.pelo, suelo)
    semilla = int.from_bytes(cosa.id.encode()[:6], "little") % 2 ** 32
    abrigo = pelo.pelaje(pieles, cosa.pelo, hondo, semilla=semilla, suelo=suelo)
    for p, (v, _) in zip(partes, pieles):
        d, n = abrigo.campo.mira(v)
        p.verts = v - (d[:, None] + 0.0003) * n
    return partes, pelo.dibujar(abrigo, pixel, semilla=semilla + 1, suelo=suelo)


def animar(cosa, pixel):
    """An animal in its place: skins, strands (coat and whiskers) and eyes."""
    base = animal.lineal(cosa.color or COLORES[MATERIALES["pelaje"]["color"]])
    semilla = int.from_bytes(cosa.id.encode()[:6], "little") % 2 ** 32
    pieles, abrigo, bigotes, ojos = animal.vestir(cosa.pieza, cosa.alto, cosa.pelo, (base, base * (0.27, 0.19, 0.14), 0.35 * base + 0.65 * animal.lineal("#efe4d0")), pixel, semilla)
    c, s = np.cos(cosa.giro), np.sin(cosa.giro)
    gira, at = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]), np.array(cosa.at)
    for h in (abrigo, bigotes):
        h.puntos = (h.puntos @ gira.T + at).astype(np.float32)
    marcos = []
    for centro, ejes, radio in ojos:
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = gira @ ejes * radio, gira @ centro + at
        marcos.append({"marco": m.tolist(), "iris": "#9a9a46"})
    return [Parte(v @ gira.T + at, f, "piel", color=k) for v, f, k in pieles], [abrigo, bigotes], {"ojos": marcos}


def tirar(plano, salida: Path, calidad="normal", hilos=None, limite=600):
    """Render to `salida`. Returns what the engine reported."""
    size, samples = CALIDAD[calidad]
    exe = _blender()
    with tempfile.TemporaryDirectory(prefix="isyvg-foto-") as tmp:
        tmp = Path(tmp)
        mallas, cosas = {}, []
        for i, c in enumerate(plano.cosas):
            parts = []
            partes, vivo = malla(c, True), {}
            if c.pieza in animal.ANIMALES:
                partes, h, vivo = animar(c, pixel_en(plano, c, size))
                for n, x in enumerate(h):
                    mallas |= {f"c{i}h{n}{k}": v for k, v in (("p", x.puntos), ("r", x.radio), ("t", x.tono), ("c", x.tinte))}
                vivo["hebras"] = [f"c{i}h{n}" for n in range(len(h))]
            elif c.pelo:
                partes, h = vestir(c, partes, pixel_en(plano, c, size))
                mallas |= {f"c{i}h{k}": v for k, v in (("p", h.puntos), ("r", h.radio), ("t", h.tono))}
            for j, p in enumerate(partes):
                key = f"c{i}p{j}"
                mallas[key + "v"], mallas[key + "f"] = p.verts, p.caras
                if p.uv is not None:
                    mallas[key + "u"] = p.uv
                if p.color is not None:
                    mallas[key + "c"] = p.color
                parts.append({"clave": key, "papel": p.papel})
            m = MATERIALES.get(c.material)
            d = {"id": c.id, "at": c.at, "partes": parts, "material": m and {
                "receta": m["receta"], "rugoso": m["rugoso"],
                "tono": m.get("tono") or (c.color or COLORES[m["color"]] if m["color"] else None)}}
            d |= vivo
            if c.pelo and not vivo:
                d["pelo"] = f"c{i}h"
            if c.dibujo:
                d["imagen"] = f"lamina{i}.png"
                _lamina(c.dibujo, tmp / d["imagen"])
            cosas.append(d)
        np.savez(tmp / "mallas.npz", **mallas)
        (tmp / "plano.json").write_text(json.dumps({
            "lugar": plano.lugar, "luz": plano.luz, "lado": plano.lado, "expo": LUCES[plano.luz]["expo"] * EXPO_LUGAR.get(plano.lugar, 1),
            "ojo": plano.ojo, "mira": plano.mira, "lente": plano.lente, "enfoque": plano.enfoque, "apertura": plano.apertura,
            "tamano": size, "muestras": samples, "hilos": hilos or max(1, (os.cpu_count() or 2) // 2),
            "flama": {"noche": 26.0}.get(plano.luz, 60.0), "cosas": cosas}), encoding="utf-8")
        cmd = [exe, "-b", "--factory-startup", "--python-exit-code", "3", "--python", str(DENTRO), "--", str(tmp)]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                                start_new_session=True, preexec_fn=_hijo)
        try:
            log, _ = proc.communicate(timeout=limite)
        except BaseException as e:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            if isinstance(e, subprocess.TimeoutExpired):
                raise MotorError("TARDO_DEMASIADO", f"Blender pasó de {limite} s. Usa calidad rapida o menos cosas") from None
            raise
        foto = tmp / "foto.png"
        if proc.returncode or not foto.is_file():
            tail = [x for x in log.splitlines() if x.strip()][-12:]
            raise MotorError("BLENDER_FALLO", f"salida {proc.returncode}: " + " | ".join(tail)[-1500:])
        salida.parent.mkdir(parents=True, exist_ok=True)
        part = salida.with_name(salida.name + ".part")
        # Blender signs its PNG with dates and times: same scene, same bytes without them.
        Image.open(foto).convert("RGB").save(part, "PNG")
        os.replace(part, salida)
        return json.loads((tmp / "dentro.json").read_text()) | {"tamano": size, "muestras": samples}
