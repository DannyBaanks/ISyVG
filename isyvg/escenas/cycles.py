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
import threading
from collections import deque
from contextlib import suppress
from itertools import chain, repeat
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from . import agua, animal, nubes, pelo, pelo_vivo
from .escena import malla, suelta
from .formas import Parte
from .vocabulario import COLORES, EXPO_LUGAR, LUCES, MATERIALES

DENTRO = Path(__file__).with_name("cycles_dentro.py")
CALIDAD = {"rapida": ((640, 400), 48), "normal": ((960, 600), 128), "fina": ((1600, 1000), 384)}
# Samples for a frame with hair. A video needs fewer than a photo: each frame is
# also cleaned with its neighbours. The strands a coat may have grow with the frame.
CUADRO = {"rapida": (48, 300_000), "normal": (64, 450_000), "fina": (32, 450_000)}
# Light through a cloud costs far more, and what comes out is soft: it cleans well.
CON_NUBES = {"rapida": 32, "normal": 24, "fina": 16}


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


def amable():
    os.nice(10)  # the person is using this computer


def _hijo():
    amable()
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


def semilla(cosa):
    return int.from_bytes(cosa.id.encode()[:6], "little") % 2 ** 32


def vestir(cosa, partes, pixel):
    """Skin and strands of a furry thing: together they fill the size it asked for."""
    suelo = cosa.at[2]
    pieles, hondo = pelo.bajo_el_pelo([(p.verts, p.caras) for p in partes], cosa.pelo, suelo)
    abrigo = pelo.pelaje(pieles, cosa.pelo, hondo, semilla=semilla(cosa), suelo=suelo)
    for p, (v, _) in zip(partes, pieles):
        p.verts = _a_la_piel(abrigo, v)
    return partes, pelo.dibujar(abrigo, pixel, semilla=semilla(cosa) + 1, suelo=suelo)


def _a_la_piel(abrigo, v):
    # In a few goes: a corner has further to go than it is deep.
    for _ in range(8):
        d, n = abrigo.campo.mira(v)
        v = v - (d[:, None] + 0.0003) * n
    return v


def _colores(cosa):
    """The coat it asked for, its dark marks and its pale parts."""
    base = animal.lineal(cosa.color or COLORES[MATERIALES["pelaje"]["color"]])
    return base, base * (0.27, 0.19, 0.14), 0.35 * base + 0.65 * animal.lineal("#efe4d0")


def _animado(vivo, n, toca):
    """The same as animar(), for frame n of a video."""
    pieles, hebras, ojos, parpados = vivo.cuadro(n, toca)
    lista = [{"marco": m.tolist(), "iris": "#9a9a46"} for m in ojos] + [{"marco": m.tolist(), "parpado": vivo.parpado.tolist()} for m in parpados]
    return [Parte(v, f, "piel", color=k) for v, (_, f, k, _) in zip(pieles, vivo.suelos)], hebras, {"ojos": lista}


def animar(cosa, pixel):
    """An animal in its place: skins, strands (coat and whiskers) and eyes."""
    pieles, abrigo, bigotes, ojos = animal.vestir(cosa.pieza, cosa.alto, cosa.pelo, _colores(cosa), pixel, semilla(cosa))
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


def _charco(plano):
    return dict(zip(("aguav", "aguaf", "aguad"), agua.leer(plano.agua[1])))


def _montar(plano, tmp: Path, size, samples, hilos, vestidas=None, aire=None, **mas):
    """Leave in `tmp` what cycles_dentro.py reads. vestidas: {id: (parts, strands)} of coats already solved."""
    mallas, cosas = {}, []
    for i, c in enumerate(plano.cosas):
        parts = []
        partes, vivo = malla(c, True), {}
        if c.pieza in animal.ANIMALES:
            partes, h, vivo = vestidas[c.id] if vestidas else animar(c, pixel_en(plano, c, size))
            for n, x in enumerate(h):
                mallas |= {f"c{i}h{n}{k}": v for k, v in (("p", x.puntos), ("r", x.radio), ("t", x.tono), ("c", x.tinte))}
            vivo["hebras"] = [f"c{i}h{n}" for n in range(len(h))]
        elif c.pelo:
            partes, h = vestidas[c.id] if vestidas else vestir(c, partes, pixel_en(plano, c, size))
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
    if aire:
        mas["nubes"], m = aire.nubes()
        mallas |= m
        mas["parejo"] = aire.parejo
    if plano.agua:
        mas["agua"] = plano.agua[0]
        mallas |= _charco(plano)
    np.savez(tmp / "mallas.npz", **mallas)
    (tmp / "plano.json").write_text(json.dumps({
        "lugar": plano.lugar, "luz": plano.luz, "lado": plano.lado, "expo": LUCES[plano.luz]["expo"] * EXPO_LUGAR.get(plano.lugar, 1),
        "ojo": plano.ojo, "mira": plano.mira, "lente": plano.lente, "enfoque": plano.enfoque, "apertura": plano.apertura,
        "tamano": size, "muestras": samples, "hilos": hilos or max(1, (os.cpu_count() or 2) // 2),
        "flama": {"noche": 26.0}.get(plano.luz, 60.0), "cosas": cosas} | mas), encoding="utf-8")


def _abrir_blender(tmp, **k):
    cmd = [_blender(), "-b", "--factory-startup", "--python-exit-code", "3", "--python", str(DENTRO), "--", str(tmp)]
    return subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                            start_new_session=True, preexec_fn=_hijo, **k)


def _fallo(proc, log):
    tail = [x for x in log if x.strip()][-12:]
    return MotorError("BLENDER_FALLO", f"salida {proc.returncode}: " + " | ".join(tail)[-1500:])


def _guardar(foto: Image.Image, salida: Path):
    salida.parent.mkdir(parents=True, exist_ok=True)
    part = salida.with_name(salida.name + ".part")
    # Blender signs its PNG with dates and times: same scene, same bytes without them.
    foto.save(part, "PNG")
    os.replace(part, salida)


def tirar(plano, salida: Path, calidad="normal", hilos=None, limite=600):
    """Render to `salida`. Returns what the engine reported."""
    size, samples = CALIDAD[calidad]
    _blender()
    with tempfile.TemporaryDirectory(prefix="isyvg-foto-") as tmp:
        tmp = Path(tmp)
        _montar(plano, tmp, size, samples, hilos, aire=nubes.respirar(plano, calidad, hilos) if nubes.hay(plano) else None)
        proc = _abrir_blender(tmp)
        try:
            log, _ = proc.communicate(timeout=limite)
        except BaseException as e:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            if isinstance(e, subprocess.TimeoutExpired):
                raise MotorError("TARDO_DEMASIADO", f"Blender pasó de {limite} s. Usa calidad rapida o menos cosas") from None
            raise
        if proc.returncode or not (tmp / "foto.png").is_file():
            raise _fallo(proc, log.splitlines())
        _guardar(Image.open(tmp / "foto.png").convert("RGB"), salida)
        return json.loads((tmp / "dentro.json").read_text()) | {"tamano": size, "muestras": samples}


def filmar(planos, pelajes, carpeta: Path, calidad="rapida", hilos=None, limite=600, fps=24):
    """One PNG per frame, with one Blender that stays open: only what moved is sent again.

    planos: the scene at each frame, all with the same camera. pelajes: what
    video.mecer returns. `limite`: seconds for one frame. The air is solved as
    the frames go by, pushed by what moves in them.
    """
    aire = nubes.respirar(planos[0], calidad, hilos) if nubes.hay(planos[0]) else None
    size, (samples, tope) = CALIDAD[calidad][0], CUADRO[calidad]
    if aire:
        samples = CON_NUBES.get(calidad, samples)
    fin = planos[-1]
    peinados, radio, campos = {}, {}, {}
    for c in fin.cosas:
        campos[c.id] = None
        if c.pieza in animal.ANIMALES:
            pelajes[c.id].peinar(pixel_en(fin, c, size), _colores(c), tope)
            radio[c.id] = c.alto + c.pelo.largo
        elif c.pelo:
            a = pelajes[c.id][0]
            peinados[c.id], radio[c.id], campos[c.id] = pelo.peinar(a, pixel_en(fin, c, size), semilla=semilla(c) + 1), a.radio, a.campo
        campos[c.id] = campos[c.id] or pelo.Campo([(p.verts, p.caras) for p in suelta(c)[:1]], 0.012)

    def toca(c, cosas):
        # Strands stay out of the table and of what presses on them.
        suya = pelo_vivo.Pose(*c.pose)
        out = [e for o in cosas if o is not c and (e := pelo_vivo.Estorbo(campos[o.id], pelo_vivo.Pose(*o.pose))).cerca(suya, radio[c.id])]
        return out + [pelo_vivo.mesa(0.0)] * bool(c.pose[1][2] > 0)

    def cabello(n, c, cosas):
        """Each frame the same strands, somewhere else."""
        return peinados[c.id].hebras(pelajes[c.id][1][n], *c.pose, toca(c, cosas))

    vestidas = {}
    for c in fin.cosas:
        if c.pieza in animal.ANIMALES:
            vestidas[c.id] = _animado(pelajes[c.id], -1, toca(c, fin.cosas))
        elif c.pelo:
            partes = suelta(c, True)
            for p in partes:
                p.verts = _a_la_piel(pelajes[c.id][0], p.verts) @ c.pose[0].T + c.pose[1]
            vestidas[c.id] = partes, cabello(-1, c, fin.cosas)
    listos = []
    with tempfile.TemporaryDirectory(prefix="isyvg-video-") as tmp:
        tmp = Path(tmp)
        # Everything is built, and the light measured, as the video ends: where it stays the longest.
        _montar(fin, tmp, size, samples, hilos, vestidas, aire, cuadros=True)
        proc = _abrir_blender(tmp, stdin=subprocess.PIPE)
        log, tarde = [], False

        def matar():
            nonlocal tarde
            tarde = True
            os.killpg(proc.pid, signal.SIGKILL)

        def espera(que):
            reloj = threading.Timer(limite, matar)
            reloj.start()
            try:
                for x in proc.stdout:
                    if x.strip() == que:
                        return
                    log.append(x)
            finally:
                reloj.cancel()
            proc.wait()
            raise MotorError("TARDO_DEMASIADO", f"Un cuadro pasó de {limite} s. Usa calidad rapida o menos cosas") if tarde else _fallo(proc, log)
        def fotos():
            ultimo = 0
            for n, plano in enumerate(planos):
                if n and aire and aire.aire:
                    aire.corre(1 / fps, plano.cosas)
                if n and not (aire and aire.aire) and not plano.agua and _igual(planos, pelajes, ultimo, n):
                    yield None
                else:
                    va = {}
                    for i, (c, o) in enumerate(zip(plano.cosas, fin.cosas)):
                        m = np.eye(4)
                        m[:3, :3] = c.pose[0] @ o.pose[0].T
                        m[:3, 3] = c.pose[1] - m[:3, :3] @ o.pose[1]
                        va[f"c{i}"] = m
                        if c.pieza in animal.ANIMALES:
                            partes, hebras, vivo = _animado(pelajes[c.id], n, toca(c, plano.cosas))
                            va |= {f"c{i}p{j}v": p.verts - np.array(c.at) for j, p in enumerate(partes)} | {f"c{i}h{j}p": h.puntos for j, h in enumerate(hebras)}
                            va[f"c{i}ojos"] = np.array([e["marco"] for e in vivo["ojos"]])
                        elif c.pelo:
                            va[f"c{i}hp"] = cabello(n, c, plano.cosas).puntos
                    if aire:
                        dice, m = aire.nubes()
                        va |= m | {q["clave"] + "lo": q["lo"] for q in dice}
                    if plano.agua:
                        va |= _charco(plano)
                    np.savez(tmp / "cuadro.npz", **va)
                    with suppress(BrokenPipeError):      # if it is gone, espera() says why
                        proc.stdin.write("cuadro\n")
                        proc.stdin.flush()
                    espera("ISYVG CUADRO")
                    ultimo = n
                    yield Image.open(tmp / "foto.png").convert("RGB")

        try:
            espera("ISYVG LISTO")
            # Neighbours only help where things stay put: with moving fog or water they leave ghosts.
            for n, foto in enumerate(fotos() if aire and aire.aire or fin.agua else _estabilizar(fotos())):
                png = carpeta / f"cuadro_{n:03d}.png"
                if foto is None:
                    shutil.copyfile(listos[-1], png)
                else:
                    _guardar(foto, png)
                listos.append(png)
        finally:
            with suppress(BrokenPipeError):
                proc.stdin.close()
            try:
                proc.wait(20)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        return listos, json.loads((tmp / "dentro.json").read_text()) | {
            "motor": "blender", "tamano": size, "muestras": samples, "mechones": {k: len(a[0].largo) if isinstance(a, tuple) else a.mechones for k, a in pelajes.items()}}


def _igual(planos, pelajes, ultimo, n):
    """Compare to the last render so small steps can add up to visible motion."""
    return (all(abs(a.pose[1] - b.pose[1]).max() < 5e-5 and abs(a.pose[0] - b.pose[0]).max() * b.alto < 5e-5
                for a, b in zip(planos[ultimo].cosas, planos[n].cosas))
            and all(abs(a[1][n] - a[1][ultimo]).max() < 5e-5 if isinstance(a, tuple) else a.igual(n, ultimo) for a in pelajes.values()))


def _continuidad(a, b):
    """Confidence that two successive samples still show the same surface."""
    delta = np.abs(np.subtract(a, b, dtype=np.int16)).max(axis=2).astype(np.uint8)
    # A thin moving edge can change just one pixel. A softer one changes a whole
    # patch. Only the motion test looks at neighbours, never the output colour.
    zona = np.asarray(Image.fromarray(delta).filter(ImageFilter.BoxBlur(2)))
    cambio = np.maximum(delta * np.float32(0.5), zona)
    return np.clip(2 - cambio / 10, 0, 1)


def _estabilizar(fotos):
    """Reduce Cycles shimmer at a fixed camera, with four frames on each side.

    Each step towards a neighbour must agree, so a passing object cuts off the
    history on both sides. None repeats the last finished PNG and breaks the
    window. Only a fixed number of frames is kept, even for long takes.
    """
    radio = 4
    ventana = deque([None] * radio, maxlen=2 * radio + 1)
    for foto in chain(fotos, repeat(None, radio)):
        if foto is None:
            ventana.append(None)
        else:
            rgb = np.asarray(foto)
            enlace = None if ventana[-1] is None else _continuidad(ventana[-1][0], rgb)
            ventana.append((rgb, enlace))
        if len(ventana) < ventana.maxlen:
            continue
        if ventana[radio] is None:
            yield None
            continue
        centro = ventana[radio][0]
        suma = centro.astype(np.float32) * (radio + 1)
        total = np.full(centro.shape[:2], radio + 1, dtype=np.float32)
        for paso in (-1, 1):
            confianza = 1
            for d in range(1, radio + 1):
                i = radio + paso * d
                if ventana[i] is None:
                    break
                # The later of each pair carries the link back to its predecessor.
                confianza = confianza * ventana[max(i, i - paso)][1]
                peso = confianza * (radio + 1 - d)
                suma += ventana[i][0] * peso[..., None]
                total += peso
        yield Image.fromarray(np.rint(suma / total[..., None]).astype(np.uint8))
