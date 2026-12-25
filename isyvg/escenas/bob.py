"""The way out to pixels for quick pictures: Bob, a 1.25 MB path tracer.

Same contract as cycles.py: a solved Plano in, a PNG out, plus what the
engine reported. The mesh is the fine one, the same Blender gets, exported as
OBJ per part (the coarse one is only for measuring: its flat faces show in the
picture); Bob only puts material, light and camera. Its colors do not match
Cycles yet, so auto keeps it for calidad="rapida".
Calibrations from the corpus run: Bob's aperture is a diameter in metres,
not an f-stop; exposure is measured like Cycles (small picture first, aim
at the light's expo); the golden-hour wall has no visible_shadow in Bob,
so that light carries its own recipe. Bob is not vendored and never
downloaded at runtime: ISYVG_BOB, then `bob` on PATH, then ~/.local/bin.
"""

from __future__ import annotations

import json
import math
import os
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from .cycles import CALIDAD, MotorError, _hijo, _lamina
from .escena import malla, suelta
from .vocabulario import COLORES, EXPO_LUGAR, LUCES, MATERIALES

INSTALAR = ("Instala Bob desde https://github.com/Bndrwe/bob/releases "
            "(descarga bob-linux-x86_64 y SHA256SUMS, verifica con sha256sum -c) "
            "o pon la ruta del binario en ISYVG_BOB")


def encontrar():
    """The Bob binary, or None. An ISYVG_BOB that does not exist is no Bob."""
    env = os.environ.get("ISYVG_BOB")
    if env:
        p = Path(env).expanduser()
        return str(p) if p.is_file() and os.access(p, os.X_OK) else None
    return shutil.which("bob") or next(
        (str(p) for p in (Path.home() / ".local/bin/bob", Path("/usr/local/bin/bob"))
         if p.is_file() and os.access(p, os.X_OK)), None)


def mitad():
    """Half the cores, like Cycles: the person is using this computer."""
    return max(1, (os.cpu_count() or 2) // 2)


# ------------------------------------------------------------------ mesh out
def _obj(path, verts, caras, uv=None):
    """OBJ with duplicate vertices welded (lathe centre rings), so Bob
    sees closed solids where the shape is closed. Two vertices are the same
    when they would be written the same, to the micrometre."""
    todo = np.asarray(verts, float) if uv is None else np.hstack([verts, uv])
    todo = np.round(todo, 6) + 0.0  # + 0.0: no "-0.000000"
    _, primero, quien = np.unique(todo, axis=0, return_index=True, return_inverse=True)
    orden = np.argsort(primero)  # keep the order they came in
    puesto = np.empty_like(orden)
    puesto[orden] = np.arange(len(orden))
    uniq, remap = todo[primero[orden]], (puesto[quien.reshape(-1)] + 1).tolist()
    lines = ["v %.6f %.6f %.6f" % tuple(v) for v in uniq[:, :3].tolist()]
    if uv is not None:
        lines += ["vt %.6f %.6f" % tuple(v) for v in uniq[:, 3:].tolist()]
    pon = "{0}/{0}".format if uv is not None else str
    for f in caras.tolist() if isinstance(caras, np.ndarray) else caras:
        idx = list(dict.fromkeys(remap[i] for i in f))
        if len(idx) >= 3:
            lines.append("f " + " ".join(map(pon, idx)))
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- materials
def _mat_cosa(cosa):
    m = MATERIALES.get(cosa.material)
    if m is None:  # naranja carries its own skin, by papel
        return 'mat(color="#d9731f", roughness=0.36, subsurface=0.18, sss_radius=(0.006,0.002,0.0006))'
    tono = m.get("tono") or (cosa.color or (COLORES[m["color"]] if m["color"] else "#cccccc"))
    r, receta = m["rugoso"], m["receta"]
    if receta == "esmalte":
        preset = "ceramic" if cosa.material == "ceramica" else "plastic"
        return f'mat("{preset}", color="{tono}", roughness={r}, clearcoat=0.35)'
    if receta == "mate":
        preset = "clay" if cosa.material == "barro" else "rubber"
        return f'mat("{preset}", color="{tono}", roughness={r})'
    if receta == "vidrio":
        return 'mat("glass", ior=1.5, roughness=0.0)'
    if receta == "metal":
        preset = {"acero": "steel", "cobre": "copper", "oro": "gold"}[cosa.material]
        return f'mat("{preset}", color="{tono}", metallic=1.0, roughness={r}, aniso=0.4)'
    if receta == "madera":
        return f'mat("wood", color="{tono}", roughness={r}, shader="wood")'
    if receta == "marmol":
        return f'mat("marble", color="{tono}", roughness={r}, shader="marble", subsurface=0.06, sss_radius=0.004)'
    if receta == "tela":
        return f'mat("fabric", color="{tono}", roughness={r}, sheen=0.22)'
    if receta == "cera":
        return f'mat(color="{tono}", roughness={r}, subsurface=0.75, sss_radius=(0.022,0.011,0.005))'
    return f'mat(color="{tono}", roughness={r})'


def _mat_papel(papel, cosa, imagen, luz):
    if papel == "cuerpo":
        return _mat_cosa(cosa)
    if papel == "lamina":
        return (f'mat(texture="{imagen}", roughness=0.55, clearcoat=0.25)' if imagen
                else 'mat(color="#a89a85", roughness=0.8)')
    if papel == "flama":
        e = 8 if luz == "noche" else 20
        return f'mat(color="#ff9e52", emissive=(1,0.62,0.32), emission={e}, roughness=1)'
    return {
        "hojas": 'mat(color="#ebdfc6", roughness=0.92)',
        "naranja": 'mat(color="#e67c1f", roughness=0.36, subsurface=0.18, sss_radius=(0.006,0.002,0.0006))',
        "rabito": 'mat(color="#5a6b2f", roughness=0.8)',
        "mecha": 'mat(color="#1a1512", roughness=0.9)',
        "agua": 'mat("water", ior=1.33, roughness=0.0)',
        "te": 'mat("glass", color="#cc5c17", ior=1.33, roughness=0.0)',
        "leche": 'mat(color="#e8e0d0", roughness=0.12, subsurface=0.5, sss_radius=(0.006,0.005,0.004))',
        "cafe": 'mat(color="#2a1508", roughness=0.045, clearcoat=0.4)',
    }.get(papel, 'mat(color="#cccccc", roughness=0.8)')


# ---------------------------------------------------------------------- set
def _set(plano, out):
    if plano.lugar in ("estudio", "estudio_oscuro"):
        n, r, back, w = 24, 0.7, 1.7, 5.0
        prof = [(-3.5, 0), (back - r, 0)] + [(back - r + r * np.sin(a), r - r * np.cos(a))
                                             for a in np.linspace(0, np.pi / 2, n)] + [(back, 4.0)]
        verts = [(x, y, z) for y, z in prof for x in (-w, w)]
        caras = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)]
        _obj(out / "fondo.obj", verts, caras)
        col = "#e2ddd4" if plano.lugar == "estudio" else "#2b2d31"
        return [f'fondo = load("fondo.obj") | mat(color="{col}", roughness=0.62)']
    if plano.lugar == "mesa_madera":
        mesa = 'mesa = box(3.0, 1.85, 0.05, at=(0,-0.175,-0.025)) | mat("wood", color="#8f6440", roughness=0.42, shader="wood", plank=0.135)'
        pared = "#8c8f86"
    else:
        mesa = 'mesa = box(3.0, 1.85, 0.05, at=(0,-0.175,-0.025)) | mat("marble", color="#dcd9d3", roughness=0.12, shader="marble")'
        pared = "#c9beb0"
    # In Cycles the wall does not cast shadow; Bob has no such flag, so the
    # lights below are placed/calibrated knowing the wall is really there.
    return [mesa, f'pared = box(12.0, 0.05, 6.0, at=(0,1.525,1.0)) | mat(color="{pared}", roughness=0.85)']


def _luces(plano):
    side = -1 if plano.lado == "izquierda" else 1
    mid = (0, 0, 0.06)
    out = []

    def panel(at, to, w, h, power, col="(1,1,1)"):
        out.append(f"light(\"area\", at={at}, look={to}, size=({w},{h}), power={power}, color={col})")

    if plano.luz == "ventana":
        out.append("world(color=(0.80,0.86,1.0), strength=0.10)")
        o = np.array([side * 1.25, -0.12, 0.72])
        inward = np.array(mid) - o
        inward = inward / np.linalg.norm(inward)
        along = np.array([0, 1, 0.]) - inward * inward[1]
        along = along / np.linalg.norm(along)
        up = np.cross(inward, along)
        up = up if up[2] > 0 else -up
        for i in (-1, 0, 1):
            for j in (-0.5, 0.5):
                at = o + along * i * 0.34 + up * j * 0.56
                panel(tuple(round(float(x), 4) for x in at),
                      tuple(round(float(x), 4) for x in at + inward), 0.31, 0.52, 4.2, "(0.96,0.98,1.0)")
        panel((-side * 1.5, -0.5, 0.7), mid, 1.0, 1.0, 1.3, "(1,0.93,0.84)")
    elif plano.luz == "dorada":
        # Calibrated in the corpus run: the wall blocks the sun in Bob, so
        # the world stays low and a warm panel does the arriving.
        out.append("world(color=(0.55,0.64,0.95), strength=0.06)")
        d = np.array([-side * 1.0, -0.30, -0.44])
        d = d / np.linalg.norm(d)
        out.append(f"light(\"sun\", dir={tuple(round(float(x), 4) for x in d)}, power=18.0, color=(1.0,0.66,0.36))")
        panel((side * 1.6, 0.9, 0.5), mid, 0.7, 0.9, 9.0, "(1,0.62,0.32)")
    elif plano.luz == "nublado":
        out.append("world(color=(0.86,0.92,1.0), strength=0.85)")
        panel((side * 0.5, -0.4, 1.7), mid, 2.4, 2.0, 24.0, "(0.95,0.98,1.0)")
    elif plano.luz == "estudio":
        out.append("world(color=(1,1,1), strength=0.30)")
        panel((side * 0.95, -0.75, 0.95), mid, 0.75, 0.95, 26.0)
        panel((-side * 1.0, 0.62, 0.55), mid, 0.16, 1.1, 13.0, "(0.93,0.96,1.0)")
        panel((0, 0.15, 1.35), mid, 1.0, 0.6, 9.0)
        panel((-side * 1.2, -0.9, 0.4), mid, 0.9, 0.9, 3.0)
    else:  # noche
        out.append("world(color=(0.10,0.16,0.36), strength=0.035)")
        panel((side * 0.62, 0.16, 0.62), mid, 0.17, 0.17, 5.5, "(1.0,0.66,0.38)")
        panel((-side * 1.6, 0.4, 0.9), mid, 0.6, 1.1, 0.55, "(0.42,0.58,1.0)")
    return out


def _pone(pose):
    """Bob's words to put a loose part in its pose. It turns x, then y, then z."""
    R, p = pose
    ry = math.asin(max(-1.0, min(1.0, -R[2, 0])))
    if abs(R[2, 0]) > 1 - 1e-9:   # looking straight along: x and z turn the same way, z does it all
        rx, rz = 0.0, math.atan2(-R[0, 1], R[1, 1])
    else:
        rx, rz = math.atan2(R[2, 1], R[2, 2]), math.atan2(R[1, 0], R[0, 0])
    a = ", ".join(f"{math.degrees(x) + 0.0:.4f}" for x in (rx, ry, rz))
    return f" | rot({a}) | move({', '.join(f'{float(x) + 0.0:.6f}' for x in p)})"


def traducir(plano, outdir, size=(640, 400), spp=32, exposure=None, pipe_name="escena.pipe", hilos=None):
    """Plano -> (pipe path, {part name: cosa id}). Meshes land beside it, and
    those already there are reused: they do not depend on size or exposure."""
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    lines = [f"# Plano ISyVG -> Bob: {plano.nombre} lugar={plano.lugar} "
             f"luz={plano.luz}/{plano.lado} camara={plano.camara}"]
    lines += _set(plano, out)
    duenos = {}
    for i, cosa in enumerate(plano.cosas):
        imagen = None
        if cosa.dibujo:
            imagen = f"lamina{i}.png"
            if not (out / imagen).exists():
                _lamina(cosa.dibujo, out / imagen)  # same librsvg print as Cycles
        # What moves is saved once, loose, and Bob places it: its grain goes with it.
        for j, p in enumerate(malla(cosa, True) if cosa.pose is None else suelta(cosa, True)):
            name = f"c{i}__{p.papel}{j}"
            duenos[name] = cosa.id
            if not (out / f"{name}.obj").exists():
                _obj(out / f"{name}.obj", p.verts, p.caras, p.uv)
            lines.append(f'{name} = load("{name}.obj") | smooth(35) | '
                         f"{_mat_papel(p.papel, cosa, imagen, plano.luz)}{_pone(cosa.pose) if cosa.pose else ''}")
    lines += _luces(plano)
    fov_v = math.degrees(2 * math.atan(11.25 / plano.lente))
    ojo = tuple(round(float(x), 5) for x in plano.ojo)
    mira = tuple(round(float(x), 5) for x in plano.mira)
    # Bob's aperture is a diameter in metres: lente_mm / fstop / 1000.
    lines.append(f"camera({ojo}, {mira}, fov={fov_v:.3f}, "
                 f"aperture={plano.lente / plano.apertura / 1000:.5f}, focus={plano.enfoque:.4f})")
    exp = "" if exposure is None else f", exposure={exposure}"
    lines.append(f"render(size={size}, spp={spp}, seed=19, ground=false, tonemap=agx, "
                 f"threads={hilos or mitad()}{exp})")
    pipe = out / pipe_name
    pipe.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return pipe, duenos


# ------------------------------------------------------------------- running
def _correr_bob(exe, pipe, png, limite, visibility=True):
    """One Bob run, stdout to a file so a chatty engine cannot fill RAM."""
    cmd = [exe, "eval", "--json"] + (["--visibility"] if visibility else [])
    if png:
        cmd += ["--render", png]
    cmd.append(pipe.name)
    log = pipe.with_suffix(".log")
    with log.open("wb") as fh:
        try:
            proc = subprocess.Popen(cmd, cwd=pipe.parent, stdout=fh, stderr=subprocess.STDOUT,
                                    start_new_session=True, preexec_fn=_hijo)
        except OSError as e:  # wrong architecture, half a download, no permission
            raise MotorError("BOB_NO_ABRE", f"{exe} no abre en esta computadora ({e.strerror or e})") from None
        try:
            proc.wait(timeout=limite)
        except BaseException as e:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            if isinstance(e, subprocess.TimeoutExpired):
                raise MotorError("TARDO_DEMASIADO", f"Bob pasó de {limite} s. Usa calidad rapida o menos cosas") from None
            raise
    text = log.read_bytes()[-262144:].decode("utf-8", "replace")
    try:
        data = json.loads(text[text.index("{"):])
    except (ValueError, IndexError):
        data = {}
    if proc.returncode or not data.get("ok"):
        tail = " | ".join(x for x in text.splitlines() if x.strip())[-1500:]
        raise MotorError("BOB_FALLO", f"salida {proc.returncode}: {tail}")
    return data


def _abrir(path):
    try:
        return Image.open(path).convert("RGB")
    except OSError as e:  # missing or broken picture
        raise MotorError("BOB_FALLO", f"Bob no dejó bien {path.name}: {type(e).__name__}") from None


def _mean_lin(path):
    a = np.asarray(_abrir(path)).astype(float) / 255
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    return float((lin @ [0.2126, 0.7152, 0.0722]).mean())


def _exposicion(exe, plano, tmp, limite, hilos=None):
    """Like Cycles: a small picture first, exposure aimed at the light."""
    target = LUCES[plano.luz]["expo"] * EXPO_LUGAR.get(plano.lugar, 1)
    exp = 0.0
    for _ in range(3):
        pipe, _ = traducir(plano, tmp, size=(160, 100), spp=8, exposure=exp, pipe_name="medir.pipe", hilos=hilos)
        _correr_bob(exe, pipe, "medir.png", limite, visibility=False)
        ajuste = math.log2(target / max(_mean_lin(tmp / "medir.png"), 1e-5))
        exp = round(exp + ajuste, 3)
        if abs(ajuste) < 0.08:
            break
    return exp


def tirar(plano, salida: Path, calidad="normal", hilos=None, limite=600):
    """Render to `salida` with Bob. Returns what the engine reported."""
    size, samples = CALIDAD[calidad]
    exe = encontrar()
    if not exe:
        raise MotorError("SIN_BOB", f"No encuentro Bob. {INSTALAR}; "
                                    "con motor=auto se pinta con Blender")
    with tempfile.TemporaryDirectory(prefix="isyvg-bob-") as tmp:
        tmp = Path(tmp)
        exp = _exposicion(exe, plano, tmp, limite, hilos)
        pipe, duenos = traducir(plano, tmp, size=size, spp=samples, exposure=exp, hilos=hilos)
        data = _correr_bob(exe, pipe, "foto.png", limite)
        foto = _abrir(tmp / "foto.png")
        visibilidad = {}
        for parte, v in (data.get("visibility", {}).get("parts") or {}).items():
            cid = duenos.get(parte)
            if cid is None:
                continue
            fila = visibilidad.setdefault(cid, {"pixeles": 0, "caja": None})
            fila["pixeles"] += int(v.get("visible_pixels") or 0)
            bb = v.get("visible_bbox_px")
            if bb:
                fila["caja"] = bb if fila["caja"] is None else [
                    min(fila["caja"][0], bb[0]), min(fila["caja"][1], bb[1]),
                    max(fila["caja"][2], bb[2]), max(fila["caja"][3], bb[3])]
        salida.parent.mkdir(parents=True, exist_ok=True)
        fd, part = tempfile.mkstemp(dir=salida.parent, prefix=salida.name + ".", suffix=".part")
        os.close(fd)
        try:
            foto.save(part, "PNG")  # converted: no engine metadata
            os.replace(part, salida)
        except BaseException:
            Path(part).unlink(missing_ok=True)
            raise
        return {"motor": "bob", "tamano": size, "muestras": samples, "exposicion": exp,
                "visibilidad": visibilidad, "avisos_bob": data.get("warnings") or []}
