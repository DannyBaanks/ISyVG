"""python3 -m isyvg.escenas foto|revisar|video|palabras|fallos|corpus

Exit codes: 0 drawn or clean, 2 rejected (nothing written), 1 it broke.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import Rechazo, corpus, fallos, fisica, foto, revisar
from . import vocabulario as v


SOLA = """{
 "escena": "una naranja",
 "lugar": "mesa_madera",
 "luz": "nublado",
 "camara": "detalle",
 "cosas": [{"pieza": "naranja"}]
}"""

EJEMPLO = """{
 "escena": "repisa de metales",
 "lugar": "mesa_marmol",
 "luz": "ventana",
 "camara": "tres_cuartos",
 "cosas": [
  {"id": "caja1", "pieza": "caja", "material": "madera", "alto_cm": 9, "giro": 12},
  {"id": "esfera1", "pieza": "esfera", "material": "cobre", "alto_cm": 6, "sobre": "caja1"},
  {"id": "vaso1", "pieza": "vaso", "contenido": "agua", "junto_a": "caja1", "lado": "derecha", "separacion_cm": 3},
  {"id": "hondo", "pieza": "cuenco", "material": "ceramica", "color": "marino", "junto_a": "caja1", "lado": "izquierda"},
  {"pieza": "esfera", "material": "oro", "alto_cm": 5, "dentro": "hondo"},
  {"pieza": "esfera", "material": "acero", "alto_cm": 5, "dentro": "hondo"},
  {"id": "cuadro1", "pieza": "cuadro", "junto_a": "caja1", "lado": "detras",
   "dibujo": "CANVAS 200 160 #f4efe4\\nCOLOR #2b5c8f\\nWIDTH 5\\nMOVE 15 120\\nLINE 70 45\\nLINE 105 95\\nLINE 135 60\\nLINE 185 120\\nCLOSE"}
 ]
}"""

PLUMA = """CÓMO SE DIBUJA (campo «dibujo» de un cuadro; un renglón por orden, separados por \\n)
  CANVAS ancho alto #fondo   siempre la primera. El 0 0 es la esquina de arriba a la izquierda y todo queda adentro
  COLOR #rrggbb              color del trazo        FILL #rrggbb o none   relleno de lo que cierres con CLOSE
  WIDTH n                    grueso del trazo; en 200 de ancho, 4 o 5 se ve bien y 1 casi no se ve
  MOVE x y                   levanta la pluma y la lleva ahí
  LINE x y                   traza desde donde está hasta x y (solo dos números)
  QUAD cx cy x y             curva con un punto que la jala        CURVE c1x c1y c2x c2y x y   curva con dos
  CLOSE                      cierra la figura
  Lo que no está aquí no existe: no hay círculo, rectángulo ni letras. Se arman así:
  rectángulo de 40 30 a 120 90:  MOVE 40 30 / LINE 120 30 / LINE 120 90 / LINE 40 90 / CLOSE
  círculo con centro 100 80 y radio 40 (cada jalón es 0.55 del radio, aquí 22):
  MOVE 140 80 / CURVE 140 102 122 120 100 120 / CURVE 78 120 60 102 60 80 / CURVE 60 58 78 40 100 40 / CURVE 122 40 140 58 140 80 / CLOSE"""

# Widest side in cm at the usual height; a test keeps it true to the shapes.
ANCHOS = {"plato": 25, "libro": 21, "cuadro": 19, "cuenco": 15, "taza": 11, "naranja": 8, "botella": 8, "vaso": 7, "vela": 5}


def palabras():
    """The whole guide: what a scene looks like first, then the words."""
    out = ["QUÉ PONER: lo que te pidieron, y nada que no te pidieron. Si es una sola cosa, va sola: el fondo vacío está bien.",
           "Si piden una situación (una cena, un escritorio), pon lo que de verdad hay ahí. Un cuadro solo si lo piden o si hace falta un dibujo", "",
           "Los dos ejemplos enseñan cómo se escribe, no qué poner. No copies sus cosas", "",
           "EJEMPLO DE UNA SOLA COSA", SOLA, "", "EJEMPLO DE VARIAS COSAS, con todos los modos de acomodar y un dibujo", EJEMPLO, "",
           "CAMPOS DE LA ESCENA: " + ", ".join(v.CAMPOS_ESCENA) + ". Solo «cosas» es obligatorio; «foco» es el id de la cosa que manda",
           "CAMPOS DE CADA COSA: " + ", ".join(v.CAMPOS_COSA) + ". Solo «pieza» es obligatorio; pon «id» si otra cosa la va a nombrar",
           "", "PIEZAS (alto_cm usual, rango; materiales)"]
    for k, p in v.PIEZAS.items():
        a, lo, hi = p["alto"]
        more = [w for w, on in (("lleva «contenido»", p.get("llena")), ("aguanta otra cosa «sobre»", p.get("apoyo")), ("lleva «dibujo»", p.get("dibujo")),
                                (f"guarda «dentro» {' o '.join(v.RUEDAN)}", k == "cuenco"),
                                *((f"también se le dice «{otro}»", k == es) for otro, es in v.IGUALES.items())) if on]
        out.append(f"  {k:<9} {a} ({lo} a {hi})  {', '.join(p['va']) or 'trae su material'}" + (f"  [{'; '.join(more)}]" if more else ""))
    tinted = ", ".join(k for k, m in v.MATERIALES.items() if m["color"])
    out += ["  De animales solo hay gato, sentado y atigrado: su color es el del pelo y trae pecho y patas claros. Con la cámara detalle y foco en él, sale su cara. No hay otros animales, personas ni otra comida. Si te piden algo que no está, no lo cambies por otra cosa: pinta lo demás y anótalo en la escena, \"no_tengo\": [\"un paraguas\"]. Si falta lo principal, deja \"cosas\": [] y dilo todo ahí", "",
            "PELO (con \"material\": \"pelaje\"): \"pelo\": \"" + "\", \"".join(v.PELOS) + "\" (" + ", ".join(f"{cm:g}" for cm in v.PELOS.values()) + " cm; en un gato, " + ", ".join(f"{cm:g}" for cm in v.PIEZAS["gato"]["pelos"].values()) + ").",
            "  O con más detalle: \"pelo\": {\"tipo\": \"largo\", \"largo_cm\": 4, \"peso\": 3}. Peso 1 es pelo seco, 0.3 esponjado y 4 pesado o húmedo",
            "  Cómo cae no se pide: el sistema lo calcula con su largo y su peso", "",
            "LO QUE FLOTA: \"caliente\": true en " + ", ".join(v.HUMEAN) + " con «contenido» saca vapor; \"apagada\": true en una vela, un hilo de humo.",
            "  En la escena, \"niebla\": " + "; ".join(f"{k} ({t})" for k, t in v.NIEBLAS.items()) + ". El vapor y el humo lucen más con estudio_oscuro y luz estudio",
            "  Cómo sube y se enreda no se pide: sale de su calor. Lo pinta Blender", "",
            f"COLORES (solo en {tinted}): {', '.join(v.COLORES)} o #rrggbb", f"CONTENIDOS: {', '.join(v.CONTENIDOS)}",
            "LUGARES (escribe el nombre, no la descripción): " + "; ".join(f"{k} ({t})" for k, t in v.LUGARES.items()),
            "LUCES: " + "; ".join(f"{k}, {t['dice']}" for k, t in v.LUCES.items()) + ". Con lado: {\"tipo\": \"ventana\", \"lado\": \"derecha\"}",
            "CAMARAS: " + "; ".join(f"{k}, {t['dice']}" for k, t in v.CAMARAS.items()), "",
            "DÓNDE VA CADA COSA (una sola de estas, y la cosa que nombras va antes en la lista)",
            "  \"sobre\": id     encima, centrada",
            "  \"dentro\": id    adentro de un cuenco; se acomodan solas, hasta 5",
            f"  \"junto_a\": id   al lado, sin chocar. Con \"lado\" ({', '.join(v.LADOS)}) y \"separacion_cm\" (2 si no dices)",
            "  \"en_cm\": [x, y]  el centro de la cosa, medido desde el centro de la mesa: x a la derecha, y hacia atrás.",
            "                    Entre dos centros va al menos la suma de sus medios anchos (plato y taza: 18). Anchos usuales: " + ", ".join(f"{k} {n}" for k, n in ANCHOS.items()) + ". Si dudas, usa junto_a",
            "  nada            se acomoda sola en el hueco más cercano; suele quedar bien",
            "  Si son varias cosas, deja de 1 a 5 cm entre ellas y júntalas a una principal. Lo alto va atrás y lo chico adelante",
            "", "MOTOR: «--calidad rapida» sale con Bob, para probar; normal y fina, con Blender. Los colores de Bob",
            "  no son los finales. Si Bob no puede, pinta Blender y avisa. ISYVG_BOB apunta al binario, ISYVG_MOTOR fija el motor",
            "", "VIDEO: python3 -m isyvg.escenas video escena.json -o carpeta (con --sin-pintar solo simula, para ver qué va a pasar)",
            "  La misma escena más \"video\": {\"segundos\": 3, \"fps\": 24} (fps " + ", ".join(map(str, fisica.FPS)) + ") y, en lo que cae,",
            "  \"movimiento\": \"cae\", \"desde_cm\": 25 y \"empuje\": " + ", ".join(fisica.EMPUJES) + ". Empuja hacia la cosa de junto_a",
            "  Un gato no lleva movimiento: está vivo. Voltea a ver lo que cae o rueda, mueve orejas y cola, respira y parpadea, sentado en su lugar",
            "  Con «pelaje» el pelo se mueve y se aplasta solo, y algo puede caer «sobre» una cosa peluda. Lo pinta Blender y tarda bastante más",
            "  El vapor, el humo y la niebla baja también se mueven, y lo que cae los empuja. Una escena donde solo flota algo no necesita que nada caiga",
            "  Los demás también tienen peso: se mueven si algo los golpea. No van " + ", ".join(fisica.SIN_FISICA),
            "  El agua, el café, el té y la leche también se mueven: si algo golpea o cae en una cosa con «contenido», salpica, flota lo que pesa poco y se derrama si se vuelca",
            "    Algo puede caer «dentro» de un cuenco lleno. Un solo líquido por video, sin pelaje. Lo pinta Blender y tarda bastante más",
            "", PLUMA]
    return "\n".join(out)


def _falta(plano):
    if plano.no_tengo:
        print(f"FALTA {', '.join(plano.no_tengo)}. Díselo a quien te lo pidió: no sale en la imagen")


def _informe(r):
    for c in r.cosas:
        print(f"  {c['id']:<12} se ve {c['visible']:.0%}  caja {c['caja']}")
    _falta(r.plano)
    for p in r.avisos:
        print(f"AVISO {p.codigo} {p.donde}: {p.dice}")
    if not r.avisos:
        print("Sin avisos")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="isyvg.escenas", description="Escenas con materia y luz, en pixeles")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, text in (("revisar", "resuelve y mira sin pintar"), ("foto", "pinta un PNG")):
        p = sub.add_parser(name, help=text)
        p.add_argument("escena", type=Path)
        if name == "foto":
            p.add_argument("-o", "--salida", type=Path, required=True)
            p.add_argument("--calidad", choices=("rapida", "normal", "fina"), default="normal")
            p.add_argument("--hilos", type=int)
            p.add_argument("--motor", choices=("auto", "bob", "blender"),
                           help="auto: Bob para rapida, Blender para lo demás (defecto; ISYVG_MOTOR)")
    p = sub.add_parser("video", help="simula lo que cae y lo pinta cuadro por cuadro")
    p.add_argument("escena", type=Path)
    p.add_argument("-o", "--salida", type=Path, help="carpeta para los cuadros, el MP4 y acta.json")
    p.add_argument("--calidad", choices=("rapida", "normal", "fina"), default="rapida")
    p.add_argument("--hilos", type=int)
    p.add_argument("--gif", action="store_true", help="también un GIF chico")
    p.add_argument("--sin-pintar", action="store_true", help="solo la física, en un segundo")
    sub.add_parser("palabras", help="todo el vocabulario")
    p = sub.add_parser("fallos", help="lo que el sistema ha anotado solo")
    p.add_argument("--rehacer", action="store_true", help="vuelve a armar el índice desde lo crudo")
    p = sub.add_parser("corpus", help="vuelve a correr los casos guardados")
    p.add_argument("--locales", action="store_true", help="también los que esta computadora ha visto")
    p.add_argument("--motor", choices=("auto", "bob", "blender"),
                   help="pinta de verdad los casos que llegan a foto con este motor")
    p.add_argument("--publicar", metavar="HUELLA", help="copia un caso local al repositorio")
    p.add_argument("--por-que", default="")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "palabras":
            print(palabras())
        elif a.cmd == "revisar":
            _informe(revisar(a.escena))
        elif a.cmd == "foto":
            r = foto(a.escena, a.salida, a.calidad, hilos=a.hilos, motor=a.motor)
            _informe(r)
            print(f"OK {a.salida} {r.motor['tamano'][0]}x{r.motor['tamano'][1]} motor={r.motor.get('motor', '?')}")
        elif a.cmd == "video":
            if not a.salida and not a.sin_pintar:
                ap.error("falta -o con la carpeta, o --sin-pintar")
            return _video(a)
        elif a.cmd == "fallos":
            _fallos(a.rehacer)
        elif a.publicar:
            print(f"OK {corpus.publicar(a.publicar, a.por_que)}")
        else:
            return _corpus(a.locales, a.motor)
        return 0
    except Rechazo as e:
        for p in e.problemas:
            print(f"DENY {p.codigo} {p.donde}: {p.dice}", file=sys.stderr)
        return 2
    except (OSError, RuntimeError, KeyError) as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 1


def _video(a):
    from .video import quieta, video
    r = video(a.escena, a.salida, a.calidad, a.hilos, a.gif, not a.sin_pintar)
    for t in r.fisica["toques"]:
        if t["rapidez"] > 0.02:   # the rest only settles
            print(f"  {t['t']:.2f} s  {' y '.join(f'«{x}»' for x in t['entre'])} se tocan a {t['rapidez']:.2f} m/s")
    quieto = next((f["t"] for n, f in enumerate(r.fisica["cuadros"]) if all(quieta(c) for g in r.fisica["cuadros"][n:] for c in g["cosas"].values())), None)
    print("  todo queda quieto a los " + f"{quieto:.2f} s" if quieto is not None else "  algo se sigue moviendo al final")
    _falta(r.plan.plano)
    for p in r.avisos:
        print(f"AVISO {p.codigo} {p.donde}: {p.dice}")
    if r.carpeta:
        print(f"OK {r.carpeta} {len(r.fisica['cuadros'])} cuadros de {r.pintura['tamano'][0]}x{r.pintura['tamano'][1]}")
    return 0


def _fallos(again):
    root = fallos.carpeta()
    if not root or not root.exists():
        print("Todavía no hay nada anotado")
        return
    idx = fallos.rehacer() if again else fallos.indice()
    tot = idx.pop("_total", {"corridas": 0, "limpias": 0})
    print(f"{tot['corridas']} corridas, {tot['limpias']} sin un solo fallo · {root}")
    for h, e in sorted(idx.items(), key=lambda kv: -kv[1]["veces"]):
        best = max(e["curas"].items(), key=lambda kv: kv[1])[0] if e["curas"] else "sin cura todavía"
        print(f"{e['veces']:>5}  {h}  ·  {best}")
    asked = [h.split(":", 1) for h in idx if "_DESCONOCID" in h]
    if asked:
        print("Palabras que han pedido y no existen: " + ", ".join(sorted({x[1].split(":")[-1] for x in asked})))


def _corpus(local, motor=None):
    cases = [*corpus.casos_repo(), *(corpus.casos_locales() if local else ())]
    bad = 0
    for c, verdict, got in corpus.probar(cases, motor=motor):
        bad += verdict == "cambio" and c["origen"] == "repo"
        print(f"{verdict:<8} {c['origen']:<5} {c['caso']}" + (f"  esperaba {sorted(c['espera'])}, dio {sorted(got)}" if verdict == "cambio" else ""))
    print(json.dumps({"casos": len(cases), "cambiaron": bad}))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
