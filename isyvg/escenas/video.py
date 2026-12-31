"""A scene that moves: the same words plus what falls, painted frame by frame.

    {"video": {"segundos": 3, "fps": 24},
     "cosas": [{"pieza": "libro"},
               {"pieza": "naranja", "junto_a": "libro", "movimiento": "cae", "desde_cm": 25, "empuje": "suave"}]}

Nothing is animated by hand. The scene is solved as for a picture, Rapier says
where each thing is at each frame, the camera is placed once so the whole path
fits, the exposure is measured once, and Bob paints. With hair, the coats move
in small steps along those poses and Blender paints. Same scene, same video.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field, replace
from math import ceil, floor
from pathlib import Path

import numpy as np

from . import agua, animal, animal_vivo, bob, cycles, fisica, nubes, pelo, pelo_vivo
from .cycles import CALIDAD, MotorError
from .escena import Plano, Problema, Rechazo, _encuadrar, malla, resolver, suelta
from .fallos import Corrida
from .vocabulario import PIEZAS

CAMPOS = ("movimiento", "desde_cm", "empuje")
MOVIMIENTOS = ("cae",)


@dataclass
class Plan:
    """A solved video: the picture's plan, how long, and what is free to move."""
    plano: Plano
    segundos: float
    fps: int
    cuerpos: list[dict]
    caen: list[str]

    @property
    def cuadros(self):
        return round(self.segundos * self.fps)


@dataclass
class InformeVideo:
    plan: Plan
    fisica: dict
    avisos: list[Problema]
    archivos: dict = field(default_factory=dict)
    carpeta: Path | None = None
    pintura: dict = field(default_factory=dict)


def _entre(v, lo, hi):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi


def planificar(raw) -> Plan:
    """Check what only a video has, solve the rest as a picture. Fail-closed."""
    mal: list[Problema] = []

    def no(codigo, donde, dice, *huella):
        mal.append(Problema(codigo, donde, dice, ":".join([codigo, *map(str, huella)])))

    if not isinstance(raw, dict):
        raise Rechazo([Problema("NO_ES_ESCENA", "", "Una escena es un objeto JSON con «cosas»", "NO_ES_ESCENA")])
    vid = raw.get("video", {})
    if not isinstance(vid, dict):
        no("VIDEO", "video", "«video» es un objeto: {\"segundos\": 3, \"fps\": 24}", "forma")
        vid = {}
    for k in vid:
        if k not in ("segundos", "fps"):
            no("CAMPO_DESCONOCIDO", f"video.{str(k)[:40]}", "Los campos de «video» son: segundos, fps", "video", str(k)[:40])
    segundos, fps = vid.get("segundos", 3), vid.get("fps", 24)
    if not _entre(segundos, 0.5, 10):
        no("VIDEO", "video.segundos", "Dura de 0.5 a 10 segundos", "segundos")
    if fps not in fisica.FPS or isinstance(fps, (bool, float)):
        no("VIDEO", "video.fps", f"Los cuadros por segundo son {', '.join(map(str, fisica.FPS))}", "fps")

    quieta = {k: v for k, v in raw.items() if k != "video"}
    cosas = raw.get("cosas") if isinstance(raw.get("cosas"), list) else []
    quieta["cosas"] = [{k: v for k, v in c.items() if k not in CAMPOS} if isinstance(c, dict) else c for c in cosas]
    mueve = {}
    for n, c in enumerate(cosas):
        if not isinstance(c, dict):
            continue
        aqui, pieza = f"cosas[{n}]", c.get("pieza")
        if pieza in fisica.SIN_FISICA:
            sirven = ", ".join(p for p in PIEZAS if p not in fisica.SIN_FISICA)
            no("SIN_FISICA", f"{aqui}.pieza", f"En un video todavía no va «{pieza}», porque {fisica.SIN_FISICA[pieza]}. Van: {sirven}", pieza)
        if pieza in animal.ANIMALES and (extra := [k for k in CAMPOS if k in c]):
            no("SE_MUEVE_SOLO", f"{aqui}.{extra[0]}", f"«{pieza}» se mueve solo: voltea a ver lo que pasa. Quítale «{extra[0]}» y ponle movimiento a otra cosa", pieza)
            continue
        if "movimiento" not in c:
            if extra := [k for k in CAMPOS if k in c]:
                no("SIN_MOVIMIENTO", f"{aqui}.{extra[0]}", f"«{extra[0]}» va junto con \"movimiento\": \"cae\"", extra[0])
            continue
        if c["movimiento"] not in MOVIMIENTOS:
            no("MOVIMIENTO", f"{aqui}.movimiento", f"Por ahora las cosas solo caen: \"movimiento\": \"{MOVIMIENTOS[0]}\"", str(c["movimiento"])[:40])
        if not _entre(c.get("desde_cm", 20), 0, 100):
            no("DESDE", f"{aqui}.desde_cm", "Cae desde 0 a 100 cm arriba de su lugar", "desde_cm")
        if not isinstance(c.get("empuje", "nada"), str) or c.get("empuje", "nada") not in fisica.EMPUJES:
            no("EMPUJE", f"{aqui}.empuje", f"Los empujes son: {', '.join(fisica.EMPUJES)}", str(c.get("empuje"))[:40])
        if pieza == "vela":
            no("SE_DERRAMA", f"{aqui}.pieza", "Una vela encendida no puede caer: la flama se pintaría de lado", "vela")
        mueve[n] = c
    vivos = any(isinstance(c, dict) and c.get("pieza") in animal.ANIMALES for c in cosas)
    flota = isinstance(raw.get("niebla"), str) or any(isinstance(c, dict) and (c.get("caliente") or c.get("apagada")) for c in cosas)
    if cosas and not mueve and not mal and not vivos and not flota:
        no("SIN_MOVIMIENTO", "cosas", "Nada se mueve. Ponle a una cosa \"movimiento\": \"cae\" y «desde_cm»", "nada")
    try:
        plano = resolver(quieta, set(mueve))
    except Rechazo as e:
        raise Rechazo([*mal, *e.problemas]) from None
    if mal:
        raise Rechazo(mal)

    # Nothing was rejected, so the solved things come in the order they were asked.
    cual = {c.id: c for c in plano.cosas}
    cuerpos = []
    for n, cosa in enumerate(plano.cosas):
        if n not in mueve:
            cuerpos.append(fisica.cuerpo(cosa))
            continue
        c = mueve[n]
        meta = next((cual[c[k]] for k in ("junto_a", "sobre") if c.get(k) in cual), None) or next((o for o in plano.cosas if o is not cosa), None)
        way = np.array(meta.at[:2]) - np.array(cosa.at[:2]) if meta else np.zeros(2)
        way = way / np.linalg.norm(way) if np.linalg.norm(way) > 1e-6 else np.array([1.0, 0.0])
        v = way * fisica.EMPUJES[c.get("empuje", "nada")]
        cuerpos.append(fisica.cuerpo(cosa, c.get("desde_cm", 20) / 100, (float(v[0]), float(v[1]), 0.0)))
    return Plan(plano, float(segundos), fps, cuerpos, [plano.cosas[n].id for n in mueve])


def _poner(plano, cuadro):
    """The plan with every thing where the physics has it in this frame."""
    return replace(plano, cosas=[replace(c, pose=(fisica.matriz(cuadro["cosas"][c.id]["q"]), np.array(cuadro["cosas"][c.id]["p"])))
                                 for c in plano.cosas])


def _en_mesa(plano):
    return [c for c in plano.cosas if c.pose[1][2] > 0]


def _se_mueven(plan, sale):
    """The things whose liquid does not stay still: they are touched, they fall or they are pushed."""
    libres = {c["id"] for c in plan.cuerpos}
    toca = {k for t in sale["toques"] if set(t["entre"]) <= libres for k in t["entre"]}
    a, b = sale["cuadros"][0]["cosas"], sale["cuadros"][-1]["cosas"]
    return [c for c in plan.plano.cosas if c.contenido and (c.id in toca or c.id in plan.caen or np.linalg.norm(np.subtract(a[c.id]["p"], b[c.id]["p"])) > 0.002)]


def _mojar(plan, llenas, calidad, carpeta):
    """The same bodies again, now with the liquid that moves among them."""
    if len(cuales := sorted({c.contenido for c in llenas})) > 1:
        raise Rechazo([Problema("DOS_LIQUIDOS", "cosas", f"Aquí se mueven {' y '.join(cuales)} a la vez, y por ahora solo se mueve un líquido por video. Sirve lo mismo en todo, o vacía uno", "DOS_LIQUIDOS")])
    if con_pelo := next((c for c in plan.plano.cosas if c.pelo), None):
        raise Rechazo([Problema("PELO_MOJADO", "cosas", f"El pelo de «{con_pelo.id}» todavía no se moja. Quítalo del video o vacía «{llenas[0].id}»", "PELO_MOJADO")])
    ids = {c.id for c in llenas}
    cuerpos = [b | {k: v for k, v in fisica.cuerpo(c, moja=True).items() if k in ("solido", "gajos", "densidad")} if c.id in ids or c.pieza not in fisica.HUECAS else b | {"solido": fisica.solido(c)}
               for b, c in zip(plan.cuerpos, plan.plano.cosas)]
    pedido = agua.pide(llenas, calidad, carpeta)
    sale = fisica.simular(cuerpos, plan.plano.lugar, plan.cuadros, plan.fps, 3600, pedido)
    plano = replace(plan.plano, cosas=[replace(c, contenido=None, caliente=False) if c.id in ids else c for c in plan.plano.cosas])
    return sale | {"agua": {"liquido": cuales[0], "celda": pedido["celda"], "carpeta": carpeta, "pedido": pedido, "cuerpos": cuerpos}}, plano


def simular(plan: Plan, calidad="rapida", carpeta: Path | None = None):
    """Run the physics and aim the camera. Returns (plan per frame, report, notices).

    With a `carpeta` for it, a liquid that something disturbs moves too.
    """
    # Hair needs to know where the body was between frames too.
    k = pelo_vivo.HZ // plan.fps if any(c.pelo for c in plan.plano.cosas) else 1
    sale = fisica.simular(plan.cuerpos, plan.plano.lugar, plan.cuadros * k, plan.fps * k)
    if k > 1:
        sale["pasos"], sale["cuadros"] = sale["cuadros"], sale["cuadros"][::k]
    if carpeta and (llenas := _se_mueven(plan, sale)):
        sale, plano = _mojar(plan, llenas, calidad, carpeta)
        pieles = agua.superficie(sale["agua"]["pedido"], sale["agua"]["cuerpos"], sale["cuadros"], calidad, carpeta)
        planos = [replace(_poner(plano, f), agua=(sale["agua"]["liquido"], p)) for f, p in zip(sale["cuadros"], pieles)]
    else:
        planos = [_poner(plan.plano, f) for f in sale["cuadros"]]
    # One camera for the whole video, so it has to see all that moves, not only
    # where it ends. What leaves the table is not followed.
    fin = {c.id: c.pose for c in planos[-1].cosas}
    paso = [p.verts for pl in planos[::max(1, plan.fps // 12)] for c in _en_mesa(pl)
            if max(abs(c.pose[0] - fin[c.id][0]).max() * c.alto, abs(c.pose[1] - fin[c.id][1]).max()) > 0.002 for p in malla(c)]
    if planos[0].agua:         # what matters is what the water does: what falls may come in from above the picture
        tope = max(c.at[2] + c.alto for c in plan.plano.cosas if c.id not in plan.caen or c.contenido) + 0.05
        paso = [v for v in (p[p[:, 2] < tope] for p in paso) if len(v)]
    base = replace(planos[-1], cosas=_en_mesa(planos[-1]) or planos[0].cosas)
    if planos[0].agua and len(v := agua.charco(sale["agua"], len(planos) - 1)):
        # What spills is the subject: what hit the vessel and rolls away may leave the picture.
        lleva = {c.id for c in plan.plano.cosas if c.contenido}
        ve = np.concatenate([v] + [p.verts for pl in planos for c in pl.cosas if c.id in lleva for p in malla(c)])
        lo, hi = ve.min(0)[:2] - 0.08, ve.max(0)[:2] + 0.08
        paso = [v] + [q for q in (p[((p[:, :2] > lo) & (p[:, :2] < hi)).all(1)] for p in paso) if len(q)]
        base.cosas = [c for c in base.cosas if c.id not in plan.caen or ((c.pose[1][:2] > lo) & (c.pose[1][:2] < hi)).all()]
    if base.foco not in {c.id for c in base.cosas}:
        base.foco = None
    _encuadrar(base, paso)
    for p in planos:
        p.mira, p.ojo, p.lente, p.apertura, p.enfoque = base.mira, base.ojo, base.lente, base.apertura, base.enfoque
    return planos, sale, _avisos(plan, planos, sale)


def quieta(k):
    """Still to the eye: Rapier waits a while before it puts things to sleep."""
    return k["dormida"] or max(map(abs, k["v"])) < 0.003 and max(map(abs, k["w"])) < 0.05


# How much of the height of a full bowl a heavy thing can take and still end up covered. Measured with
# steel balls of 3 to 8 cm in milk, in bowls of 7 to 13 cm, falling from 10 to 40 cm.
CUBRE = 0.83


def _asomadas(plan):
    """What sinks into a full bowl and is too big for it: it pushes the liquid out and stays in sight."""
    out = []
    for n, c in enumerate(plan.plano.cosas):
        hondo = next((o for o in plan.plano.cosas if o.pieza == "cuenco" and o.contenido and o is not c
                      and np.linalg.norm(o.casco.mean(0) - c.casco.mean(0)) < o.alto), None)
        if c.id not in plan.caen or not hondo or plan.cuerpos[n]["densidad"] <= agua.LIQUIDOS[hondo.contenido]["densidad"]:
            continue
        piso = c.at[2] - hondo.at[2]
        if piso + c.alto <= CUBRE * hondo.alto:
            continue
        cabe = floor((CUBRE * hondo.alto - piso) * 1000) / 10
        pide = ceil(c.alto / (CUBRE - piso / hondo.alto) * 1000) / 10
        arregla = [f"Baja su alto_cm a {cabe:g}"] * (cabe >= PIEZAS[c.pieza]["alto"][1]) + [f"sube el de «{hondo.id}» a {pide:g}"] * (pide <= PIEZAS["cuenco"]["alto"][2])
        out.append(Problema("QUEDA_ASOMADA", f"cosas[{n}]", f"«{c.id}» se hunde, pero mide {c.alto * 100:g} cm y «{hondo.id}» {hondo.alto * 100:g}: saca {hondo.contenido} y queda asomada"
                            + (". " + " o ".join(arregla) if arregla else ""), f"QUEDA_ASOMADA:{c.pieza}"))
    return out


def _avisos(plan, planos, sale):
    out, fin = _asomadas(plan), sale["cuadros"][-1]["cosas"]

    def di(codigo, n, dice, *huella):
        out.append(Problema(codigo, f"cosas[{n}]", dice, ":".join([codigo, plan.plano.cosas[n].pieza, *huella])))

    for n, c in enumerate(planos[-1].cosas):
        R, p = c.pose
        if p[2] < 0:
            di("SE_CAYO", n, f"«{c.id}» se salió de la mesa y ya no se ve. Usa menos empuje o ponla más al centro")
            continue
        if not quieta(fin[c.id]):
            di("NO_REPOSA", n, f"El video acaba y «{c.id}» todavía se mueve. Dale más segundos")
        if R[2, 2] < 0.97 and (c.contenido or c.pieza == "vela"):
            di("VOLCADA", n, f"«{c.id}» se volcó, y " + ("la flama" if c.pieza == "vela" else "lo que tiene adentro") + " se pinta de lado. Usa menos empuje o aléjala")
        if c.pieza in fisica.HUECAS and not planos[0].agua and any(_encima(pl, c.id, o.id) for pl in planos for o in pl.cosas if o.id != c.id):
            di("HUECA", n, f"Algo quedó encima de «{c.id}». La física la trata como maciza, así que nada entra en ella")
    return out


def _encima(plano, hueca, otra):
    """Does the other thing sit on the mouth of a hollow one?"""
    a, b = (next(c for c in plano.cosas if c.id == k) for k in (hueca, otra))
    mouth = a.pose[1] + a.pose[0] @ np.array([0, 0, a.alto / 2])
    near = np.linalg.norm((b.pose[1] - mouth)[:2]) < a.alto * 0.4
    return near and 0 < b.pose[1][2] - mouth[2] < b.alto / 2 + 0.002


def _pose(k):
    return pelo_vivo.Pose(fisica.matriz(k["q"]), np.array(k["p"]))


def mecer(plan: Plan, sale, hilos=None):
    """How every coat moves: {id: (coat, its locks at each frame)}, or {id: animal_vivo.Vivo}. Hair follows the bodies, it does not push them.

    Locks only meet what is around the coat, never each other, so a coat is cut
    in bunches and each processor moves some: the result is the same.
    """
    cosas = plan.plano.cosas
    cada = pelo_vivo.HZ // plan.fps
    pasos = [f["cosas"] for f in sale["pasos"][:(plan.cuadros - 1) * cada + 1]]
    asienta = round(fisica.ASIENTA * pelo_vivo.HZ)
    camino = {c.id: [(_pose(f[c.id]), f[c.id]["dormida"]) for f in [pasos[0]] * asienta + pasos] for c in cosas}
    partes = {c.id: [(p.verts, p.caras) for p in suelta(c)][:None if c.pelo else 1] for c in cosas}
    hechas, campos, piezas = {}, {}, []       # piezas: (coat, its path, how it is tied to it, whose), to be moved
    for c in cosas:
        if c.pieza in animal.ANIMALES:
            v, posturas = _despierta(c, plan, sale, pasos)
            v.posturas, base = posturas[::cada], v.base
            hechas[c.id] = v
            paso = [((base, p), False) for p in [posturas[0]] * asienta + posturas]
            piezas += [(t.abrigo, paso, t.amarre, c.id) for t in v.trozos]
        elif c.pelo:
            # Grown upright around its own middle, with no table under it: the first steps bring that.
            a = pelo.pelaje(partes[c.id], c.pelo, pelo.hondura(partes[c.id], c.pelo), semilla=cycles.semilla(c), suelo=-9.0)
            hechas[c.id], campos[c.id] = a, a.campo
            piezas.append((a, camino[c.id], None, c.id))
        campos.setdefault(c.id, None)
        campos[c.id] = campos[c.id] or pelo.Campo(partes[c.id], 0.012)
    pide = [(t, paso, [(campos[o], camino[o]) for o in campos if o != quien], cada, plan.cuadros, amarre and amarre[i])
            for a, paso, amarre, quien in piezas for i, t in a.trozos(1200)]
    de = [n for n, (a, *_) in enumerate(piezas) for _ in a.trozos(1200)]
    hilos = hilos or max(1, (os.cpu_count() or 2) // 2)
    if hilos == 1 or len(pide) == 1:
        movidas = [pelo_vivo.mover(*p) for p in pide]
    else:
        with ProcessPoolExecutor(min(hilos, len(pide)), initializer=cycles.amable) as ex:
            movidas = list(ex.map(pelo_vivo.mover, *zip(*pide)))
    formas = [np.concatenate([m for k, m in zip(de, movidas) if k == n], 1) for n in range(len(piezas))]
    for (a, _, amarre, quien), f in zip(piezas, formas):
        if amarre is None:
            hechas[quien] = a, f
        else:
            next(t for t in hechas[quien].trozos if t.abrigo is a).formas = f
    return hechas


def _despierta(c, plan, sale, pasos):
    """An animal and what it does at each step, from what the physics says happens around it."""
    centro = _pose(pasos[0][c.id])
    base = pelo_vivo.Pose(centro.giro, centro.lleva(np.array([0, 0, -c.alto / 2])))
    # Steps of the first instant count as still: things held in the air have not moved yet.
    otros = [{k: (np.array(o["p"]), np.array(o["v"])) for k, o in f.items() if k != c.id} for f in pasos]
    libres = {b["id"] for b in plan.cuerpos if not b["fijo"]}
    ruidos = []
    for t in sale["toques"]:
        quien = next((k for k in t["entre"] if k in libres), None)
        n = min(round(t["t"] * pelo_vivo.HZ), len(pasos) - 1)
        if quien and t["rapidez"] > 0.1:
            ruidos.append((t["t"], pasos[n][quien]["p"], min(1.0, t["rapidez"] / 1.5)))
    posturas = animal_vivo.vivir(c.alto, base, otros, ruidos, cycles.semilla(c))
    return animal_vivo.Vivo(c, base, cycles.semilla(c)), posturas


def pintar(planos, carpeta: Path, calidad="rapida", hilos=None, limite=600, pelajes=None, fps=24):
    """One PNG per frame, light measured once: Bob, or Blender if there is hair, water that moves or something that floats. Frames where nothing moved are copied."""
    if pelajes or nubes.hay(planos[0]) or planos[0].agua:
        return cycles.filmar(planos, pelajes or {}, carpeta, calidad, hilos, limite, fps)
    size, spp = CALIDAD[calidad]
    exe = bob.encontrar()
    if not exe:
        raise MotorError("SIN_BOB", f"Los videos los pinta Bob y no lo encuentro. {bob.INSTALAR}")
    listos, antes = [], None
    with tempfile.TemporaryDirectory(prefix="isyvg-video-") as tmp:
        tmp = Path(tmp)
        # Measured with everything at rest, where the video stays the longest.
        exp = bob._exposicion(exe, planos[-1], tmp, limite, hilos)
        for n, plano in enumerate(planos):
            png = carpeta / f"cuadro_{n:03d}.png"
            pipe, _ = bob.traducir(plano, tmp, size=size, spp=spp, exposure=exp, pipe_name="cuadro.pipe", hilos=hilos)
            text = pipe.read_bytes()
            if text == antes:
                shutil.copyfile(listos[-1], png)
            else:
                bob._correr_bob(exe, pipe, "cuadro.png", limite, visibility=False)
                bob._abrir(tmp / "cuadro.png").save(png, "PNG")
            listos.append(png)
            antes = text
    return listos, {"motor": "bob", "tamano": size, "muestras": spp, "exposicion": exp}


def armar(carpeta: Path, nombre, fps, gif=False):
    """The frames as an MP4 and, if asked, a small GIF."""
    exe = shutil.which("ffmpeg")
    if not exe:
        raise MotorError("SIN_FFMPEG", "Los cuadros ya están pintados. Para armar el video hace falta ffmpeg")
    entra = [exe, "-v", "error", "-y", "-framerate", str(fps), "-i", str(carpeta / "cuadro_%03d.png")]
    pide = [(carpeta / f"{nombre}.mp4", ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_primaries", "bt709",
                                              "-color_trc", "bt709", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-threads", "1", "-movflags", "+faststart"])]
    if gif:
        # A fixed screen pattern keeps quantization errors from spreading from
        # moving objects into otherwise identical pixels along the scanline.
        paleta = ("scale=480:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];"
                  "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle")
        pide.append((carpeta / f"{nombre}.gif", ["-vf", paleta]))
    for sale, como in pide:
        p = subprocess.run([*entra, *como, "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:v", "+bitexact", str(sale)], capture_output=True, text=True)
        if p.returncode:
            raise MotorError("FFMPEG_FALLO", p.stderr[-800:])
    return [s for s, _ in pide]


def _acta(raw, info: InformeVideo):
    """What happened, to be able to check it without watching."""
    f, plan = info.fisica, info.plan
    return {
        "escena": raw, "video": {"segundos": plan.segundos, "fps": plan.fps, "cuadros": plan.cuadros},
        "fisica": {"motor": f["motor"], "pasos_por_segundo": f["pasos_por_segundo"], "gravedad": fisica.G, "materia": "estimada, no medida",
                   "cuerpos": [{k: v for k, v in c.items() if k != "forma"} | {"forma": c["forma"]["tipo"], "masa_kg": f["masas_kg"].get(c["id"])} for c in plan.cuerpos],
                   "energia": f["energia"]},
        "toques": f["toques"], "cuadros": f["cuadros"], "pintura": info.pintura,
        "avisos": [p.dict() for p in info.avisos], "sha256": info.archivos,
    }


def video(raw, carpeta, calidad="rapida", hilos=None, gif=False, pinta=True) -> InformeVideo:
    """Solve, simulate, paint every frame and put them together in `carpeta`.

    Leaves cuadro_NNN.png, <escena>.mp4 and acta.json. With pinta=False it only
    simulates, to see what will happen before painting: about a second, or a few
    minutes if a liquid moves.
    """
    from . import _con_memoria, _leer
    run = Corrida("video", raw)
    try:
        with run:
            if isinstance(raw, Path):
                raw = _leer(raw, run)
            run.fase("resolver")
            plan = planificar(raw)
            run.fase("pintar")
            with tempfile.TemporaryDirectory(prefix="isyvg-agua-") as tmp:
                planos, sale, notas = simular(plan, calidad, Path(tmp))
                run.fallos(notas, "medir")
                info = InformeVideo(plan, sale, notas)
                if pinta:
                    pelajes = mecer(plan, sale, hilos) if any(c.pelo for c in plan.plano.cosas) else None
                    carpeta = Path(carpeta)
                    carpeta.mkdir(parents=True, exist_ok=True)
                    for old in carpeta.glob("cuadro_[0-9][0-9][0-9].png"):   # a longer take must not leave its tail
                        old.unlink()
                    pngs, info.pintura = pintar(planos, carpeta, calidad, hilos, pelajes=pelajes, fps=plan.fps)
                    run.extra["motor"] = {k: info.pintura[k] for k in ("motor", "tamano")}
                    hechos = [*pngs, *armar(carpeta, plan.plano.nombre.replace(" ", "_") or "video", plan.fps, gif)]
                    info.archivos = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in hechos}
                    info.carpeta = carpeta
                    (carpeta / "acta.json").write_text(json.dumps(_acta(raw, info), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            run.fase("medir")
    except Rechazo as e:
        _con_memoria(e.problemas)
        raise Rechazo(e.problemas) from None
    _con_memoria(info.avisos)
    return info


__all__ = ["CAMPOS", "InformeVideo", "Plan", "planificar", "simular", "video"]
