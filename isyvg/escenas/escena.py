"""From what the agent asked to a solved scene: sizes, places, camera.

Fail-closed like the pen: anything wrong raises Rechazo and nothing is drawn.
A Rechazo says which field, what is wrong and what to write instead, and
gathers every problem it can find in one pass.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from math import ceil, cos, hypot, isfinite, pi, radians, sin

import numpy as np

from . import animal, formas, pelo
from .vocabulario import (CAMARAS, CAMPOS_COSA, CAMPOS_ESCENA, CAMPOS_PELO, COLORES, CONTENIDOS, HUMEAN, IGUALES, LADOS, LUCES, LUGARES,
                          MATERIALES, MAX_COSAS, NIEBLAS, PELO_CM, PELO_PESO, PELOS, PIEZAS, QUISO, RUEDAN, SUBE)

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
NOMBRE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
FORMATOS = (960, 600)


@dataclass
class Problema:
    codigo: str
    donde: str       # path inside the scene, e.g. cosas[2].material
    dice: str        # what is wrong and how to fix it
    huella: str      # what makes it the same failure as another one

    def dict(self):
        return dict(self.__dict__)


class Rechazo(Exception):
    def __init__(self, problemas):
        self.problemas = problemas
        super().__init__("\n".join(f"{p.codigo} {p.donde}: {p.dice}" for p in problemas))


@dataclass
class Cosa:
    id: str
    pieza: str
    material: str | None
    color: str | None
    alto: float
    contenido: str | None = None
    caliente: bool = False            # what it holds steams
    apagada: bool = False             # just put out: the wick still smokes
    dibujo: str | None = None
    giro: float = 0.0
    at: tuple = (0.0, 0.0, 0.0)
    casco: np.ndarray | None = None   # convex outline of its base, placed
    pelo: pelo.Formato | None = None  # the one format of hair it is covered with
    pose: tuple | None = None         # (rotation 3x3, where its middle is): the physics put it there


@dataclass
class Plano:
    """A solved scene. Nothing here depends on who draws it."""
    nombre: str
    lugar: str
    luz: str
    lado: str
    camara: str
    foco: str | None
    cosas: list[Cosa]
    niebla: str | None = None
    no_tengo: tuple = ()              # what was asked for and is not here, in the words of who wrote the scene
    agua: tuple | None = None         # (which liquid, the file with its surface): it moved from where it was poured
    ojo: tuple = (0, 0, 0)
    mira: tuple = (0, 0, 0)
    lente: float = 85.0
    apertura: float = 8.0
    enfoque: float = 1.0
    notas: list[str] = field(default_factory=list)


def huella_escena(raw) -> str:
    return hashlib.sha256(json.dumps(raw, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def _cerca(word, options):
    hit = difflib.get_close_matches(str(word), options, 1, 0.68)
    return f"¿Quisiste decir «{hit[0]}»? " if hit else ""


def _numero(v) -> bool:
    """A finite JSON number. isfinite() alone crashes on huge ints."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    try:
        return isfinite(float(v))
    except OverflowError:
        return False


def _campo(word, options):
    """The field someone meant, when it is not one of ours."""
    if not isinstance(word, str):
        return ""
    if word == "donde":
        return "El lugar se dice con uno de estos campos: sobre, dentro, junto_a o en_cm. "
    return f"Es «{QUISO[word]}». " if QUISO.get(word) in options else _cerca(word, options)


def limpio(name) -> str:
    """Any title becomes a usable name: «Cena para dos» is cena_para_dos."""
    flat = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", flat).lstrip("_0123456789")[:32].strip("_") or "sin_nombre"


# How to draw with the pen what other models asked for by name.
_TRAZO = {"CIRCLE": "Un círculo son cuatro CURVE", "RECT": "Un rectángulo es MOVE a una esquina, tres LINE y CLOSE",
          "TRIANGLE": "Un triángulo es MOVE, dos LINE y CLOSE", "TEXT": "No hay letras: se dibujan con LINE"}
_ES = {"CIRC": "CIRCLE", "CIRCULO": "CIRCLE", "ELLIPSE": "CIRCLE", "OVAL": "CIRCLE", "ARC": "CIRCLE", "DOT": "CIRCLE", "RECTANGLE": "RECT",
       "BOX": "RECT", "SQUARE": "RECT", "TRI": "TRIANGLE", "LABEL": "TEXT", "WRITE": "TEXT"}


def _pluma(e):
    """A Deny from the pen told so it can be fixed, and what makes it the same failure."""
    op = (re.match(r"\w+", e.detail or "") or [""])[0].upper()[:20]
    if e.code == "UNKNOWN_OP":
        way = _TRAZO.get(_ES.get(op, op))
        return f"renglón {e.line}: no hay «{op}». " + (f"{way}. " if way else "") + "Para trazar hay MOVE, LINE, QUAD, CURVE y CLOSE", (e.code, op)
    if e.code == "BAD_ARITY":
        way = "LINE lleva solo a dónde llega, «LINE x y»: sale de donde te dejó la orden anterior (MOVE x y para empezar)" if op == "LINE" else e.detail
        return f"renglón {e.line}: {way}", (e.code, op)
    if e.code == "BAD_NUMBER":
        return f"renglón {e.line}: {e.detail} no es un número. Van separados por espacios, sin comas ni paréntesis", (e.code,)
    return str(e), (e.code,)


def albedo(hx: str) -> str:
    """Keep a colour inside what real surfaces reflect."""
    rgb = [int(hx[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{min(238, max(20, v)):02x}" for v in rgb)


def _casco(verts, at=(0, 0), giro=0.0):
    p = np.unique(np.round(verts[:, :2], 5), axis=0)
    p = p[np.lexsort((p[:, 1], p[:, 0]))]

    def half(points):
        out = []
        for q in points:
            while len(out) > 1 and np.cross([*(out[-1] - out[-2]), 0], [*(q - out[-1]), 0])[2] <= 0:
                out.pop()
            out.append(q)
        return out[:-1]
    hull = np.array(half(p) + half(p[::-1]))
    c, s = cos(giro), sin(giro)
    return hull @ np.array([[c, s], [-s, c]]) + np.array(at)


def _chocan(a, b, aire=0.0):
    """Separating axis: True when two convex outlines overlap."""
    for poly in (a, b):
        e = np.roll(poly, -1, 0) - poly
        n = np.stack([e[:, 1], -e[:, 0]], 1)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        pa, pb = n @ a.T, n @ b.T
        if ((pa.max(1) + aire <= pb.min(1)) | (pb.max(1) + aire <= pa.min(1))).any():
            return False
    return True


def _pelo(c, material, alto, pieza, no, palabra, aqui):
    """The format of hair of one thing. Only values: the fall is worked out, not asked for."""
    dice = c.get("pelo")
    if material != "pelaje":
        if dice is not None:
            no("SIN_PELAJE", f"{aqui}.pelo", "«pelo» va junto con \"material\": \"pelaje\"" + ("" if "pelaje" in PIEZAS[pieza]["va"] else ". Lo llevan: " + ", ".join(p for p, s in PIEZAS.items() if "pelaje" in s["va"])), pieza)
        return None
    if not isinstance(dice, dict):
        dice = {} if dice is None else {"tipo": dice}
    for k in dice:
        if k not in CAMPOS_PELO:
            no("CAMPO_DESCONOCIDO", f"{aqui}.pelo.{str(k)[:40]}", f"{_cerca(k, CAMPOS_PELO)}Los campos de «pelo» son: {', '.join(CAMPOS_PELO)}. Cómo cae no se pide: sale de su largo y su peso", "pelo", str(k)[:40])
    tipo = palabra(dice.get("tipo", "corto"), PELOS, "PELO_DESCONOCIDO", f"{aqui}.pelo.tipo", "El pelo")
    cm, peso = dice.get("largo_cm", PIEZAS[pieza].get("pelos", PELOS).get(tipo, 1)), dice.get("peso", 1)
    if not _numero(cm) or not PELO_CM[0] <= cm <= PELO_CM[1]:
        no("PELO_VALOR", f"{aqui}.pelo.largo_cm", f"El pelo mide de {PELO_CM[0]} a {PELO_CM[1]} cm", "largo_cm")
    elif cm > alto * 50:
        no("PELO_VALOR", f"{aqui}.pelo", f"Un pelo de {cm} cm es más largo que la mitad de la cosa, que mide {alto * 100:g}. Sube su alto_cm a {ceil(cm * 2)} o acorta el pelo con largo_cm", "mas_que_la_cosa")
    if not _numero(peso) or not PELO_PESO[0] <= peso <= PELO_PESO[1]:
        no("PELO_VALOR", f"{aqui}.pelo.peso", f"El peso va de {PELO_PESO[0]} (muy ligero) a {PELO_PESO[1]} (mojado); 1 es el de un pelo seco", "peso")
    if not (tipo and _numero(cm) and _numero(peso)):
        return None
    return pelo.Formato(largo=cm / 100, peso=float(peso))


def resolver(raw, caen=()) -> Plano:
    """The plan of a scene, or a Rechazo with all that is wrong. caen: the numbers of what falls in a video."""
    mal: list[Problema] = []

    def no(codigo, donde, dice, *huella):
        mal.append(Problema(codigo, donde, dice, ":".join([codigo, *map(str, huella)])))

    def palabra(value, options, codigo, donde, que):
        if isinstance(value, str) and value in options:
            return value
        cerca = _cerca(value, options)
        falta = "" if cerca or options is not PIEZAS else ". No la cambies por otra: quita esta cosa y anótala en la escena, " + json.dumps({"no_tengo": [str(value)[:40].replace("_", " ")]}, ensure_ascii=False)[1:-1]
        no(codigo, donde, f"{que} «{value}» no existe. {cerca}Hay: {', '.join(options)}{falta}", str(value)[:40])
        return None

    if not isinstance(raw, dict):
        raise Rechazo([Problema("NO_ES_ESCENA", "", "Una escena es un objeto JSON con «cosas»", "NO_ES_ESCENA")])
    for k in raw:
        if k not in CAMPOS_ESCENA:
            no("CAMPO_DESCONOCIDO", k, f"{_campo(k, CAMPOS_ESCENA)}Los campos son: {', '.join(CAMPOS_ESCENA)}", "escena", str(k)[:40])
    nombre = limpio(raw.get("escena", ""))
    lugar = raw.get("lugar", "mesa_madera")
    if isinstance(lugar, str) and lugar not in LUGARES:  # the guide's description, copied instead of the name
        lugar = next((k for k, t in LUGARES.items() if limpio(lugar) in (limpio(t), limpio(t.split(",")[0]))), lugar)
    lugar = palabra(lugar, LUGARES, "LUGAR_DESCONOCIDO", "lugar", "El lugar")
    luz = raw.get("luz", "ventana")
    lado = "izquierda"
    if isinstance(luz, dict):
        lado = palabra(luz.get("lado", lado), ("izquierda", "derecha"), "LADO_DESCONOCIDO", "luz.lado", "El lado")
        luz = luz.get("tipo", "ventana")
    luz = palabra(luz, LUCES, "LUZ_DESCONOCIDA", "luz", "La luz")
    camara = palabra(raw.get("camara", "producto"), CAMARAS, "CAMARA_DESCONOCIDA", "camara", "La cámara")

    niebla = raw.get("niebla")
    if niebla is not None:
        niebla = palabra(niebla, NIEBLAS, "NIEBLA_DESCONOCIDA", "niebla", "La niebla")

    falta = raw.get("no_tengo", [])
    if isinstance(falta, str):
        falta = [falta]
    if not isinstance(falta, list) or len(falta) > MAX_COSAS or not all(isinstance(f, str) and 0 < len(f.strip()) <= 120 for f in falta):
        no("NO_TENGO", "no_tengo", "Es una lista con lo que te pidieron y aquí no hay, en palabras: [\"un paraguas\"]")
        falta = []

    lista = raw.get("cosas")
    if lista == [] and falta and not mal:   # an honest answer, not a mistake to fix
        no("NADA_QUE_PINTAR", "cosas", f"Quedó dicho que falta: {', '.join(falta)}. Con lo que hay no se puede pintar esto; díselo así a quien te lo pidió. No hay nada que corregir")
        raise Rechazo(mal)
    if not isinstance(lista, list) or not lista:
        no("SIN_COSAS", "cosas", "Pon al menos una cosa, por ejemplo {\"pieza\": \"taza\"}")
        lista = []
    if len(lista) > MAX_COSAS:
        no("DEMASIADAS", "cosas", f"Son {len(lista)} y caben {MAX_COSAS}. Haz dos escenas")
        lista = lista[:MAX_COSAS]

    cosas: list[Cosa] = []
    cual: dict[str, Cosa] = {}
    vistos: set[str] = set()   # also the broken ones, so one mistake is not reported twice
    sobre: dict[str, str] = {}
    for n, c in enumerate(lista):
        aqui = f"cosas[{n}]"
        if not isinstance(c, dict):
            no("NO_ES_COSA", aqui, "Cada cosa es un objeto con «pieza»")
            continue
        antes = len(mal)
        for k in c:
            if k not in CAMPOS_COSA:
                no("CAMPO_DESCONOCIDO", f"{aqui}.{k}", f"{_campo(k, CAMPOS_COSA)}Los campos son: {', '.join(CAMPOS_COSA)}", "cosa", str(k)[:40])
        pieza = None
        dicha = None              # as it was asked for: that is its id when it has none
        if "pieza" in c:
            igual = IGUALES.get(c["pieza"]) if isinstance(c["pieza"], str) else None
            pieza = igual or palabra(c["pieza"], PIEZAS, "PIEZA_DESCONOCIDA", f"{aqui}.pieza", "La pieza")
            dicha = c["pieza"] if igual else pieza
        elif len(mal) == antes:   # a wrong field name was already told
            no("SIN_PIEZA", aqui, f"Falta «pieza». Hay: {', '.join(PIEZAS)}")
        cid = c.get("id") or (dicha if dicha and dicha not in vistos else f"{dicha or 'cosa'}_{n + 1}")
        if not isinstance(cid, str) or not NOMBRE.match(cid):
            no("NOMBRE", f"{aqui}.id", "Usa minúsculas, números y guion bajo", "cosa")
            cid = f"cosa_{n + 1}"
        if cid in vistos:
            no("ID_REPETIDO", f"{aqui}.id", f"Ya hay otra cosa llamada «{cid}»")
        vistos.add(cid)
        if not pieza:
            continue
        sabe = PIEZAS[pieza]
        material = c.get("material", sabe["material"])
        if material is not None:
            if palabra(material, MATERIALES, "MATERIAL_DESCONOCIDO", f"{aqui}.material", "El material") and material not in sabe["va"]:
                va = ", ".join(sabe["va"]) or "ninguno: trae el suyo"
                no("MATERIAL_NO_VA", f"{aqui}.material", f"Una pieza «{pieza}» no se hace de {material}. Va con: {va}", pieza, material)
        color = c.get("color")
        if color is not None:
            tinta = MATERIALES[material].get("color") if isinstance(material, str) and material in MATERIALES else None
            if not (isinstance(color, str) and (HEX.match(color) or color in COLORES)):
                palabra(color, COLORES, "COLOR_DESCONOCIDO", f"{aqui}.color", "El color")
                color = None
            elif isinstance(material, str) and material in MATERIALES and tinta is None:
                pinta = [m for m in sabe["va"] if MATERIALES[m]["color"]]
                no("NO_SE_PINTA", f"{aqui}.color", f"«{material}» trae su propio color. Quita «color»" + (f" o usa {', '.join(pinta)}" if pinta else ""), material)
        usual, low, high = sabe["alto"]
        alto = c.get("alto_cm", usual)
        if not _numero(alto) or not low <= alto <= high:
            no("TAMANO", f"{aqui}.alto_cm", f"Una pieza «{pieza}» mide de {low} a {high} cm; lo usual es {usual}", pieza)
            alto = usual
        formato = _pelo(c, material, alto / 100, pieza, no, palabra, aqui)
        contenido = c.get("contenido")
        if contenido is not None:
            if not sabe.get("llena"):
                no("NO_SE_LLENA", f"{aqui}.contenido", "Solo se llenan: " + ", ".join(p for p, s in PIEZAS.items() if s.get("llena")), pieza)
            palabra(contenido, CONTENIDOS, "CONTENIDO_DESCONOCIDO", f"{aqui}.contenido", "El contenido")
        for k in ("caliente", "apagada"):
            if not isinstance(c.get(k, False), bool):
                no("SI_O_NO", f"{aqui}.{k}", f"«{k}» es true o false", k)
        if c.get("caliente") and not (contenido and pieza in HUMEAN):
            no("NO_HUMEA", f"{aqui}.caliente", f"Humea lo que está servido y abierto: ponle «contenido» ({', '.join(CONTENIDOS)}) a una pieza de estas: {', '.join(HUMEAN)}", pieza)
        if c.get("apagada") and pieza != "vela":
            no("NO_SE_APAGA", f"{aqui}.apagada", "Solo se apaga una pieza «vela»", pieza)
        dibujo = c.get("dibujo")
        if dibujo is not None:
            if not sabe.get("dibujo"):
                no("SIN_LAMINA", f"{aqui}.dibujo", "El dibujo va en: " + ", ".join(p for p, s in PIEZAS.items() if s.get("dibujo")), pieza)
            elif not isinstance(dibujo, str) or not dibujo.lstrip().startswith(("CANVAS", "#")):
                no("DIBUJO", f"{aqui}.dibujo", "Es un programa ISyVG completo: su primera orden es CANVAS")
            else:
                from ..core import Deny, run
                try:
                    run(dibujo)
                except Deny as e:
                    dice, parts = _pluma(e)
                    no("DIBUJO", f"{aqui}.dibujo", dice, *parts)
        giro = c.get("giro", 0)
        if not _numero(giro):
            no("GIRO", f"{aqui}.giro", "Son grados, por ejemplo 20")
            giro = 0
        if len([k for k in ("sobre", "dentro", "junto_a", "en_cm") if k in c]) > 1:
            no("DOS_LUGARES", aqui, "Usa solo uno: sobre, dentro, junto_a o en_cm")
        roto = False
        for k in ("sobre", "dentro", "junto_a"):
            if k not in c or (isinstance(c[k], str) and c[k] in cual):
                continue
            if c[k] in list(vistos - {cid}):
                roto = True  # that thing exists but has its own problem, already told
                continue
            luego = any(isinstance(o, dict) and o.get("id", o.get("pieza")) == c[k] for o in lista[n + 1:])
            no("REFERENCIA", f"{aqui}.{k}", f"No hay ninguna cosa «{c[k]}» antes de esta" + (". Ponla antes en la lista" if luego else f". Hay: {', '.join(cual) or 'ninguna'}"), "orden" if luego else "falta")
        if roto:
            continue
        if len(mal) > antes:
            continue
        cosa = Cosa(cid, pieza, material, albedo(COLORES.get(color, color)) if color else None, alto / 100, contenido, dibujo=dibujo, giro=radians(giro), pelo=formato,
                    caliente=c.get("caliente") is True, apagada=c.get("apagada") is True)
        verts = np.concatenate([p.verts for p in formas.hacer(pieza, cosa.alto) if p.papel != "flama"])
        cosa.casco = _casco(verts, giro=cosa.giro)
        if "dentro" in c:
            _guardar(cosa, c, n, lista, cual[c["dentro"]], no, aqui, n in caen)
        else:
            _acomodar(cosa, c, cosas, cual, sobre, no, aqui, n in caen)
        if len(mal) == antes:
            cosas.append(cosa)
        cual[cid] = cosa
    foco = raw.get("foco")
    if foco is not None and not (isinstance(foco, str) and foco in vistos):
        no("REFERENCIA", "foco", f"No hay ninguna cosa «{foco}». Hay: {', '.join(cual)}", "foco")
    if mal:
        raise Rechazo(mal)
    plano = Plano(nombre, lugar, luz, lado, camara, foco, cosas, niebla, tuple(f.strip() for f in falta))
    _encuadrar(plano)
    return plano


def _acomodar(cosa, c, cosas, cual, sobre, no, aqui, cae=False):
    def poner(x, y, z=0.0):
        cosa.casco = cosa.casco + np.array([x, y])
        cosa.at = (x, y, z)

    def estorba(casco, z, aire=0.0, menos=None):
        for o in cosas:
            if o.id != menos and z < o.at[2] + o.alto - 1e-6 and o.at[2] < z + cosa.alto - 1e-6 and _chocan(casco, o.casco, aire):
                return o
        return None

    if "sobre" in c:
        base = cual[c["sobre"]]
        if not PIEZAS[base.pieza].get("apoyo"):
            no("NO_APOYA", f"{aqui}.sobre", f"Nada se sostiene sobre «{base.pieza}». " + ("Adentro sí: usa «dentro»" if base.pieza == "cuenco" else "Sirven: " + ", ".join(p for p, s in PIEZAS.items() if s.get("apoyo"))), base.pieza)
            return
        if base.pelo and not cae:     # what falls sinks by itself, as far as its weight says
            no("NO_APOYA", f"{aqui}.sobre", f"«{base.id}» está cubierta de pelo y lo de encima se hundiría. Ponla junto_a, o en un video déjala caer: \"movimiento\": \"cae\"", "pelaje")
            return
        arriba = base.alto
        if base.pieza == "plato":
            arriba = 0.0056 * base.alto / 0.024 if base.alto > 0.024 else 0.0056
        z = base.at[2] + arriba
        centro = base.casco.mean(0)
        reach = lambda casco, at: np.linalg.norm(casco - at, axis=1).min()
        foot = np.abs(cosa.casco - cosa.casco.mean(0)).max() * 0.7
        if foot > reach(base.casco, centro) * (0.72 if base.pieza == "plato" else 1.15):
            no("NO_CABE_ENCIMA", f"{aqui}.sobre", f"«{cosa.id}» es más ancha que «{base.id}». Baja su alto_cm, sube el de «{base.id}» o ponla junto_a", cosa.pieza, base.pieza)
            return
        x, y = centro - cosa.casco.mean(0)
        poner(x, y, z)
        if o := estorba(cosa.casco, z, menos=base.id):
            no("ENCIMADAS", f"{aqui}.sobre", f"Ahí ya está «{o.id}». Apílala sobre «{o.id}» o ponla junto_a", cosa.pieza, o.pieza)
        sobre[cosa.id] = base.id
        return
    if "en_cm" in c:
        p = c["en_cm"]
        if not (isinstance(p, list) and len(p) == 2 and all(_numero(v) for v in p)):
            no("LUGAR_EN", f"{aqui}.en_cm", "Son dos números en cm: [derecha, atrás]")
            return
        if hypot(*p) > 60:
            no("LEJOS", f"{aqui}.en_cm", "La mesa llega a 60 cm del centro")
            return
        poner(p[0] / 100, p[1] / 100)
        if o := estorba(cosa.casco, 0):
            no("ENCIMADAS", f"{aqui}.en_cm", f"Se mete en «{o.id}». Usa \"junto_a\": \"{o.id}\" y se acomoda sola", cosa.pieza, o.pieza)
        return
    if "junto_a" in c:
        ref = cual[c["junto_a"]]
        lado = c.get("lado", "derecha")
        if not isinstance(lado, str) or lado not in LADOS:
            no("LADO_DESCONOCIDO", f"{aqui}.lado", f"{_cerca(lado, LADOS)}Hay: {', '.join(LADOS)}", str(lado)[:40])
            return
        aire = c.get("separacion_cm", 2)
        if not _numero(aire) or not 0 <= aire <= 30:
            no("SEPARACION", f"{aqui}.separacion_cm", "De 0 a 30 cm")
            return
        d = np.array(LADOS[lado], float)
        centro = ref.casco.mean(0)
        far = max((ref.casco - centro) @ d) + max((cosa.casco - cosa.casco.mean(0)) @ -d) + aire / 100
        # Step aside for whatever else is already there, staying on the
        # table: like en_cm, the centre stays within 60 cm of the middle,
        # so a chain of junto_a cannot walk off the set.
        for extra in np.arange(0, 0.5, 0.005):
            q = centro + d * (far + extra) - cosa.casco.mean(0)
            if hypot(*(cosa.casco.mean(0) + q)) > 0.60:
                continue
            if not estorba(cosa.casco + q, 0, 0.004):
                poner(*q)
                return
        no("SIN_LUGAR", aqui, f"No cabe a la {lado} de «{ref.id}» sin salirse de la mesa (60 cm del centro). Prueba otro lado o menos separacion_cm", cosa.pieza)
        return
    if not cosas:
        poner(*(-cosa.casco.mean(0)))
        return
    # No place given: the closest free spot, tall things to the back, short ones forward.
    alta = np.mean([o.alto for o in cosas])
    fondo = 0.05 if cosa.alto > alta * 1.3 else -0.05 if cosa.alto < alta * 0.7 else 0.0
    best = None
    for i in range(-24, 25):
        for j in range(-12, 13):
            q = np.array([i * 0.02, j * 0.02])
            cost = hypot(q[0], (q[1] - fondo) * 1.7)
            if (best is None or cost < best[0]) and not estorba(cosa.casco - cosa.casco.mean(0) + q, 0, 0.018):
                best = (cost, q)
    if best is None:
        no("SIN_LUGAR", aqui, "Ya no hay lugar libre en la mesa. Quita una cosa o apila con «sobre»", cosa.pieza)
        return
    poner(*(best[1] - cosa.casco.mean(0)))


def _guardar(cosa, c, n, lista, base, no, aqui, cae=False):
    """Round things inside a bowl, in a ring, each resting on the wall."""
    donde = f"{aqui}.dentro"
    if base.pieza != "cuenco":
        no("NO_ES_HONDO", donde, f"Solo se guarda dentro de un cuenco y «{base.id}» es {base.pieza}" + (". Usa «sobre»" if PIEZAS[base.pieza].get("apoyo") else ""), base.pieza)
        return
    if cosa.pieza not in RUEDAN:
        no("NO_VA_DENTRO", donde, f"Dentro de un cuenco van: {', '.join(RUEDAN)}", cosa.pieza)
        return
    if cosa.pelo:
        no("NO_VA_DENTRO", donde, "El pelo todavía no se aplasta contra un cuenco. Usa junto_a", "pelaje")
        return
    if base.contenido and not cae:     # what falls into it makes its own room
        no("NO_VA_DENTRO", donde, f"«{base.id}» ya está lleno de {base.contenido}. Quítale «contenido», o en un video déjala caer: \"movimiento\": \"cae\"", "lleno")
        return
    juntas = {i: o for i, o in enumerate(lista) if isinstance(o, dict) and o.get("dentro") == c["dentro"]}
    lugar = list(juntas).index(n)

    def radio(pieza, alto):   # an orange is a little wider than tall
        return max(alto, float(np.ptp(formas.hacer(pieza, alto)[0].verts[:, 0]))) / 2
    r = radio(cosa.pieza, cosa.alto)
    big = r
    for o in juntas.values():
        cm = o.get("alto_cm", PIEZAS[o["pieza"]]["alto"][0]) if o.get("pieza") in RUEDAN else 0
        if isinstance(cm, (int, float)) and 0 < cm < 100:
            big = max(big, radio(o["pieza"], cm / 100))
    ring = {1: 0.0, 2: 1.03, 3: 1.19, 4: 1.46, 5: 1.75}.get(len(juntas))
    wall = 0.995   # inner radius at the rim over the height, see formas._cuenco
    needs = None if ring is None else ceil(big * (max(ring, 0.35) + 0.65) / wall * 1000) / 10
    if needs is None or base.alto * 100 < needs:
        if lugar:
            return     # already told with the first one
        top = PIEZAS["cuenco"]["alto"][2]
        no("NO_CABE_DENTRO", donde, "Caben 5 como mucho" if needs is None else f"Para {len(juntas)} cosas de {big * 200:.0f} cm, «{base.id}» necesita alto_cm {needs}" if needs <= top else
           f"{len(juntas)} cosas de {big * 200:.0f} cm no caben en ningún cuenco. Baja su alto_cm o quita algunas", str(len(juntas)))
        return
    d = big * ring
    prof = formas.hacer("cuenco", base.alto)[0].verts
    rho, zz = np.hypot(prof[:, 0], prof[:, 1]), prof[:, 2]
    near = np.abs(rho - d) < r
    # The lowest place where the ball stays above every point of the bowl.
    z = float((zz[near] + np.sqrt(r * r - (rho[near] - d) ** 2)).max()) - cosa.alto / 2
    turn = 2 * pi * lugar / len(juntas) - pi / 2
    x, y = base.casco.mean(0) + d * np.array([cos(turn), sin(turn)]) - cosa.casco.mean(0)
    cosa.casco = cosa.casco + np.array([x, y])
    cosa.at = (float(x), float(y), base.at[2] + z)


def _partes(cosa, fino):
    out = formas.hacer(cosa.pieza, cosa.alto, fino, cosa.contenido)
    return [p for p in out if p.papel != "flama"] if cosa.apagada else out


def suelta(cosa: Cosa, fino=False):
    """The parts of a thing that moves, upright, with its middle at the origin.

    The orange of a picture is a bit flat, but it rolls as a ball: drawn as it
    is, it would sink into the table at every turn. In a video it is round.
    """
    out = _partes(cosa, fino)
    for p in out:
        p.verts = p.verts - np.array([0, 0, cosa.alto / 2])
        if p.papel == "naranja":
            p.verts = p.verts * (cosa.alto / 2 / np.linalg.norm(p.verts, axis=1, keepdims=True))
    return out


def malla(cosa: Cosa, fino=False):
    """The placed parts of one thing."""
    if cosa.pose is not None:
        out = suelta(cosa, fino)
        for p in out:
            p.verts = p.verts @ cosa.pose[0].T + cosa.pose[1]
        return out
    out = _partes(cosa, fino)
    c, s = cos(cosa.giro), sin(cosa.giro)
    turn = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
    for p in out:
        p.verts = p.verts @ turn + np.array(cosa.at)
    return out


def ejes(plano):
    ojo, mira = np.array(plano.ojo), np.array(plano.mira)
    f = (mira - ojo) / np.linalg.norm(mira - ojo)
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    return ojo, f, r, np.cross(r, f)


def proyectar(plano, pts, size=FORMATOS):
    """World points to pixels plus distance along the view. 36 mm sensor."""
    ojo, f, r, u = ejes(plano)
    d = pts - ojo
    z = d @ f
    k = plano.lente / 36 * size[0]
    return np.stack([size[0] / 2 + d @ r / z * k, size[1] / 2 - d @ u / z * k, z], 1)


def _encuadrar(plano, paso=()):
    """Place the camera so the subject fills its share, and focus it.

    `paso`: points something goes through in a video; they have to fit too.
    """
    cam = CAMARAS[plano.camara]
    todas = {c.id: np.concatenate([p.verts for p in malla(c)]) for c in plano.cosas}
    solo = plano.foco and plano.camara == "detalle"
    if solo and (c := next(c for c in plano.cosas if c.id == plano.foco)).pieza in animal.ANIMALES:
        v = todas[c.id]      # up close, an animal is its face
        todas[c.id] = v[v[:, 2] > c.at[2] + c.alto * animal.cara_desde(c.pieza)]
    # What floats needs room over the thing to be seen.
    sube = [] if solo else [np.array([[*todas[c.id][:, :2].mean(0), todas[c.id][:, 2].max() + SUBE[k]]]) for c in plano.cosas for k in SUBE if getattr(c, k)]
    pts = np.concatenate([*([todas[plano.foco]] if solo else todas.values()), *paso, *sube])
    a, g = radians(cam["alza"]), radians(cam["giro"])
    away = np.array([sin(g) * cos(a), -cos(g) * cos(a), sin(a)])
    mira = (pts.min(0) + pts.max(0)) / 2
    plano.lente = cam["lente"]
    far = max(0.3, np.ptp(pts, 0).max() * plano.lente / 36 * 1.4)
    W, H = FORMATOS
    for _ in range(24):
        plano.mira, plano.ojo = tuple(map(float, mira)), tuple(map(float, mira + away * far))
        q = proyectar(plano, pts)
        lo, hi = q[:, :2].min(0), q[:, :2].max(0)
        _, _, r, u = ejes(plano)
        m = far / (plano.lente / 36 * W)
        off = (lo + hi) / 2 - np.array([W, H * (0.53 if cam["alza"] < 60 else 0.5) * 2]) / 2
        mira = mira + r * off[0] * m - u * off[1] * m
        fill = max((hi - lo) / np.array([W * cam["llena"], H * cam["llena"]]))
        far = max(0.22, far * fill)
        if abs(fill - 1) < 0.002 and abs(off).max() < 0.5:
            break
    # Depth of field: as open as the preset feels, but never blurring the subject away.
    foco = plano.foco or max(plano.cosas, key=lambda c: c.alto * (1.2 - abs(c.at[0]))).id
    zs = {k: proyectar(plano, v)[:, 2] for k, v in todas.items()}
    s = float(zs[foco].min() * 0.75 + zs[foco].mean() * 0.25)
    if len(paso):
        zs[None] = proyectar(plano, np.concatenate(paso))[:, 2]
    worst = max(max(abs(z.min() - s) / z.min(), abs(z.max() - s) / z.max()) for z in zs.values())
    lens, c = plano.lente / 1000, 0.036 / W * 2.6
    plano.enfoque = s
    plano.apertura = float(min(32, max(2.8, lens * lens * worst / ((s - lens) * c))))
