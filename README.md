# ISyVG

Pluma vectorial programable y determinista: un programa de texto se convierte en SVG.

Funciona como una pizarra mágica: el modelo (o una persona) conoce el tamaño del lienzo y mueve una pluma con órdenes explícitas: mover el cursor, subir o bajar la pluma, rectas, curvas, color, grosor, capas, IDs, deshacer y rehacer. No hay IA ni visión dentro: solo un intérprete exacto.

Hereda el contrato del pincel raster de FLOW (`FLOW/flow/paint/painter.py`): si algo falla, se rechaza el programa entero sin escribir nada, y el mismo programa produce siempre los mismos bytes.

Encima de la pluma hay un [SDK de escenas](#escenas-fotos-con-materia-y-luz): una lista corta de cosas sobre una mesa se vuelve una foto, con materiales, luz y cámara.

## Ejemplos

Los dos dibujos se generan con un script de Python que solo escribe texto ISyVG; el motor hace todo el trazado y el SVG sale determinista.

<table>
<tr>
<td align="center"><img src="docs/anime.png" width="300" alt="Chica anime dibujada solo con órdenes ISyVG"><br><sub><b>Chica anime</b></sub></td>
<td align="center"><img src="docs/paisaje.png" width="420" alt="Atardecer con sakura, montañas, lago y una chica sentada, dibujado solo con órdenes ISyVG"><br><sub><b>Atardecer con sakura</b></sub></td>
</tr>
<tr>
<td align="center" colspan="2"><img src="docs/paisaje_anim.gif" width="480" alt="Animación en bucle del atardecer con sakura, dibujada solo con ISyVG"><br><sub><b>Atardecer con sakura en animación (24 frames)</b></sub></td>
</tr>
</table>

| Ejemplo | Programa | Generador | Trazos | Tiempo de creación |
|---|---|---|---|---|
| Chica anime | `examples/anime.isyvg` | `examples/anime_gen.py` | 71 | no medido (hecho antes de esta sesión) |
| Atardecer con sakura | `examples/paisaje.isyvg` | `examples/paisaje_gen.py` | 1065 | no medido |
| Atardecer en animación | `examples/frames/frame_00..23.isyvg` | `examples/paisaje_anim.sh` | 24 frames | no medido |

Los tiempos no quedaron registrados: no hay cronómetro en las sesiones, así que no los inventé. Los commits sí dicen cuándo se cerró cada uno: `366627b` (chica anime, 2026-12-11 16:14) y `b8dc4eb` (paisaje, 16:18).

### Animación: el atardecer en bucle

`examples/paisaje_anim.sh` genera 24 programas `examples/frames/frame_NN.isyvg` a partir de `paisaje_gen.py` (con `ISYVG_FRAMES`/`ISYVG_FRAME`) y los renderiza con `isyvg run`. Lo único que añade el script es unir los PNG en un GIF con ImageMagick. Se mueven las nubes, el resplandor del sol, los pétalos (caen y se mecen), las ondas del lago y el farol. El bucle es continuo: el frame 24 vuelve al 0.

<p align="center"><img src="docs/paisaje_anim.gif" width="480" alt="Animación en bucle del atardecer con sakura, dibujada solo con ISyVG"></p>

Los colores transparentes se pintan como sólidos en el preview porque el rasterizador de ImageMagick (MSVG) ignora la opacidad; el SVG sí la conserva.

## Escenas: fotos con materia y luz

La pluma dibuja trazos planos. El SDK de escenas (`isyvg/escenas`) sirve para lo que un trazo no puede: algo de vidrio, una sombra, la luz de una vela. Dices qué hay en la mesa y de dónde viene la luz, y sale un PNG. Un dibujo ISyVG puede ir ahí, impreso dentro de un cuadro.

<table>
<tr>
<td align="center"><img src="docs/escenas/img/cuadro.jpg" width="400" alt="Un cuadro con una casa dibujada en ISyVG, entre una vela y una taza turquesa"><br><sub><b>cuadro</b>: el dibujo es <code>casa.isyvg</code></sub></td>
<td align="center"><img src="docs/escenas/img/noche.jpg" width="400" alt="Una vela encendida junto a dos libros y una taza de barro, de noche"><br><sub><b>noche</b></sub></td>
</tr>
<tr>
<td align="center"><img src="docs/escenas/img/dorada.jpg" width="400" alt="Botella de té, cuenco con leche y naranja sobre mármol, con luz de atardecer"><br><sub><b>dorada</b></sub></td>
<td align="center"><img src="docs/escenas/img/metales.jpg" width="400" alt="Caja de cobre, esfera de oro y esfera de vidrio sobre un cilindro de mármol"><br><sub><b>metales</b></sub></td>
</tr>
</table>

### Pelaje, y un gato

El pelo es un sistema. Hay un solo formato, con largo, grosor y peso, y la gravedad decide cómo cae: nadie posa un pelo. En la foto de las tres bolas solo cambian el largo y el peso.

<table>
<tr>
<td align="center"><img src="docs/escenas/img/gato_cara.jpg" width="400" alt="Cara de un gato naranja atigrado, de cerca"><br><sub><b>gato_cara</b>: cámara <code>detalle</code> con foco en el gato</sub></td>
<td align="center"><img src="docs/escenas/img/gato_gris.jpg" width="400" alt="Gato gris de pelo largo sentado junto a una taza turquesa con leche"><br><sub><b>gato_gris</b>: el mismo gato, con otro color y pelo largo</sub></td>
</tr>
<tr>
<td align="center"><img src="docs/escenas/img/gato.jpg" width="400" alt="Gato naranja atigrado sentado sobre una mesa de madera"><br><sub><b>gato</b></sub></td>
<td align="center"><img src="docs/escenas/img/pelaje.jpg" width="400" alt="Tres bolas peludas: pelo corto, largo ligero y largo pesado"><br><sub><b>pelaje</b>: corto, largo ligero y largo pesado</sub></td>
</tr>
</table>

```json
{"cosas": [{"pieza": "gato", "color": "gris", "pelo": {"tipo": "largo", "peso": 2}}]}
```

El pelo siempre lo pinta Blender, también con `--calidad rapida`, y tarda unos minutos. En los videos el pelo se mueve (más abajo). Por ahora el gato solo está sentado y no entra en ellos.

Las escenas están en `examples/escenas/`, junto con `desayuno.json` ([foto](docs/escenas/img/desayuno.jpg)).

### Cómo pintar una

Las fotos finales las pinta [Blender](https://www.blender.org/download/) y las rápidas (`--calidad rapida`) **Bob**, un trazador de luz de un solo archivo, sin dependencias. Bob tarda y ocupa mucho menos, pero sus colores no son los mismos: sirve para probar, no para comparar con las fotos de aquí. Blender se usa sin abrir ventana y con el procesador, no con la tarjeta de video (probado en Linux con Blender 5.3.1). Para poner dibujos en un cuadro también hace falta librsvg.

Bob no viene en el repositorio ni se descarga solo. Se instala desde sus [releases](https://github.com/Bndrwe/bob/releases): descarga el binario de tu sistema y `SHA256SUMS`, verifica con `sha256sum -c SHA256SUMS` y deja el binario como `bob` en tu PATH o apunta `ISYVG_BOB` a su ruta. Sin Bob todo sigue funcionando: las rápidas también las pinta Blender y el aviso `MOTOR` dice por qué. Los dos usan la mitad de los núcleos; `--hilos` lo cambia. Con `--motor bob` o `--motor blender` fuerzas uno; `ISYVG_MOTOR` fija el defecto.

```bash
pip install -e ".[escenas]"                       # numpy y Pillow
python3 -m isyvg.escenas palabras                 # la guía completa: piezas, materiales, luces, cámaras
python3 -m isyvg.escenas revisar mi_escena.json   # qué se ve y qué no, sin pintar
python3 -m isyvg.escenas foto mi_escena.json -o prueba.png --calidad rapida   # con Bob, para probar
python3 -m isyvg.escenas foto mi_escena.json -o foto.png                       # con Blender, la final
python3 -m isyvg.escenas corpus --motor bob       # el corpus pintado de verdad en Bob
```

Una escena es un JSON:

```json
{
 "lugar": "mesa_madera",
 "luz": "ventana",
 "cosas": [
  {"pieza": "libro", "color": "azul", "giro": 18},
  {"pieza": "taza", "contenido": "cafe", "sobre": "libro"},
  {"pieza": "naranja", "junto_a": "libro"}
 ]
}
```

Tú eliges las cosas y dónde van. El SDK pone las medidas reales, el encuadre, el enfoque y la exposición. Si algo no cabe, flota o no existe, contesta `DENY` y dice cómo arreglarlo. Si sale pero quedó tapado, chico o quemado, avisa.

Desde Python: `from isyvg.escenas import foto, revisar`.

### Hacer un video

Una escena también puede moverse. Dices qué cae, desde dónde y con cuánto empuje, y la física decide lo demás: nada está animado a mano.

<img src="docs/escenas/img/naranja_que_cae.gif" width="560" alt="Una naranja cae junto a un libro azul, rebota, rueda hasta tocarlo y se detiene">

```json
{
 "lugar": "mesa_madera",
 "camara": "tres_cuartos",
 "video": {"segundos": 3, "fps": 24},
 "cosas": [
  {"pieza": "libro", "color": "azul", "giro": 18},
  {"pieza": "naranja", "junto_a": "libro", "lado": "izquierda", "separacion_cm": 10,
   "movimiento": "cae", "desde_cm": 25, "empuje": "suave"}
 ]
}
```

```bash
cd isyvg/escenas/motor && bun install && cd -                                     # Rapier, una sola vez
python3 -m isyvg.escenas video mi_escena.json --sin-pintar                        # qué va a pasar, en un segundo
python3 -m isyvg.escenas video mi_escena.json -o carpeta --gif                    # los cuadros, el MP4 y acta.json
```

La física es de [Rapier](https://rapier.rs), que corre aparte con Bun o Node, y los cuadros los pinta Bob; el MP4 lo arma ffmpeg. Todo lo que está en la mesa tiene peso, así que el libro se mueve si algo lo golpea con fuerza. En `acta.json` queda dónde estuvo cada cosa en cada cuadro, qué tocó a qué y cuánta energía había. El ejemplo completo está en `examples/escenas/video/naranja_que_cae.json`.

Si algo lleva `"material": "pelaje"`, su pelo se mueve también: se queda atrás, se levanta al caer, se aplasta donde toca y vuelve. Nadie lo anima; sale del mismo formato de las fotos, con inercia y aire. Sobre algo peludo se puede dejar caer otra cosa, y se hunde lo que su peso diga. Estos videos los pinta Blender y tardan mucho más, de 25 a 40 segundos por cuadro en `rapida`. El de aquí es `examples/escenas/video/peluda_que_cae.json`.

<img src="docs/escenas/img/peluda_que_cae.gif" width="560" alt="Una bola peluda turquesa cae y choca con un cojín peludo; una naranja se hunde en el cojín">

Todavía no van el gato, el cuenco, el plato ni el cuadro. Los líquidos no se derraman, por eso lo que cae va vacío, y las cosas no se rompen. El peso, la fricción y el rebote de cada material son estimados.

### Los fallos se anotan solos

Cada corrida se guarda en `~/.local/share/isyvg/fallos/`: la escena, qué falló y, cuando la misma escena vuelve a correr bien, qué cambio la arregló. La siguiente vez, el mensaje de ese fallo ya trae lo que funcionó antes. Nadie tiene que reportar nada, y también se anota si el proceso murió a la mitad.

Eso se queda en tu computadora; no se manda a ningún lado. `python3 -m isyvg.escenas fallos` lo muestra, `ISYVG_FALLOS=/otra/ruta` lo mueve y `ISYVG_FALLOS=no` lo apaga.

Los casos de `isyvg/escenas/corpus/` son otra cosa: vienen con el repositorio y `python3 -m isyvg.escenas corpus` los vuelve a correr.

### Probado con otros modelos

La idea es que un modelo pequeño llegue a una buena imagen con solo leer la guía. Se la dimos a Qwen 4 (35B), DeepSeek 4.1 Flash y GLM 5.3, con los mismos seis pedidos. No veían las fotos y nadie retocó sus escenas.

<table>
<tr>
<td align="center"><img src="docs/escenas/img/qwen4-gato.jpg" width="400" alt="Taza de leche frente a un cuadro con un gato dormido dibujado en ISyVG"><br><sub><b>Qwen 4</b>: «un gato dormido junto a una taza de leche». No hay gatos en el SDK, así que lo dibujó</sub></td>
<td align="center"><img src="docs/escenas/img/qwen4-escritorio.jpg" width="400" alt="Pila de libros, café y un cuadro con una parábola"><br><sub><b>Qwen 4</b>: el escritorio de alguien que estudia matemáticas</sub></td>
</tr>
<tr>
<td align="center"><img src="docs/escenas/img/deepseek41-desayuno.jpg" width="400" alt="Desayuno visto desde arriba, con dos tazas y un cuenco de naranjas"><br><sub><b>DeepSeek 4.1</b>: un desayuno de domingo desde arriba</sub></td>
<td align="center"><img src="docs/escenas/img/glm53-escritorio.jpg" width="400" alt="Tres libros, café y un cuadro con una gráfica"><br><sub><b>GLM 5.3</b>: el mismo escritorio</sub></td>
</tr>
</table>

Estas son de las mejores, y sus escenas están en `examples/escenas/de-otros-modelos/`. En total, con la primera guía llegaron a foto 16 de 18 pedidos, y con la guía corregida, 18 de 18. Llegar a foto no es lo mismo que salir bien: dos gatos apenas se reconocían y a dos fotos de producto les agregaron cosas que nadie pidió. Después se corrigió la guía otra vez y se repitió solo la foto de producto, que salió limpia en los tres.

Es una corrida por pedido, y la guía se corrigió viendo esos mismos pedidos. Con pedidos nuevos no está medido.

### Lo que no hace

- Solo hay cosas de mesa: tazas, vasos, botellas, platos, cuencos, libros, velas, naranjas, cuadros y formas simples. No hay gente, animales, plantas, cuartos ni exteriores.
- Sabe si algo quedó tapado o fuera del cuadro, pero no si la foto es fea o si le sobran cosas.
- La misma escena da el mismo PNG en la misma computadora y con el mismo motor. En otra, o con otra versión del motor, no está comprobado.

El diseño está en [docs/escenas/DISENO.md](docs/escenas/DISENO.md) y los casos en [docs/escenas/CORPUS.md](docs/escenas/CORPUS.md).

## Uso rápido

```bash
pip install -e .            # la pluma, sin dependencias; pytest para las pruebas
isyvg run examples/casa.isyvg -o casa.svg
isyvg check examples/casa.isyvg          # valida y muestra el estado (cursor, paths, bbox)
python3 -m pytest -q                     # pruebas
```

Sin instalar: `python3 -m isyvg.cli run ...`.

## Lenguaje `.isyvg`

Una orden por línea. `#` al inicio de línea, o ` # ` después de una orden, es comentario (un color `#rrggbb` nunca lo es).

| Orden | Efecto |
|---|---|
| `CANVAS w h [#fondo]` | Obligatoria, primera y única. Lados enteros 1..8192. |
| `COLOR nombre #rrggbb[aa]` | Define un color y lo selecciona para el trazo. |
| `COLOR nombre` · `COLOR #hex` | Selecciona un color ya definido, o uno literal. |
| `WIDTH n` | Grosor del trazo, > 0 y <= el lado menor. Por defecto 1. |
| `FILL none\|color` | Relleno de los paths siguientes. Por defecto `none`. |
| `CAP butt\|round\|square` · `JOIN miter\|round\|bevel` | Terminaciones y uniones. Por defecto `round`. |
| `LAYER nombre` | Crea o selecciona una capa. El orden de dibujo es el de creación; existe `base`. |
| `PEN down` · `PEN up` | Con la pluma abajo, `MOVE` dibuja. `PEN up` termina el path actual. |
| `MOVE x y` | Pluma arriba: mueve el cursor. Pluma abajo: dibuja una recta. |
| `LINE x y` | Recta desde el cursor, sin importar la pluma. |
| `QUAD cx cy x y` | Curva de Bézier cuadrática. |
| `CURVE c1x c1y c2x c2y x y` | Curva de Bézier cúbica. |
| `CLOSE` | Cierra el path actual; el cursor vuelve a su inicio. |
| `ID nombre` | Nombra el path actual o, si no hay, el siguiente. |
| `UNDO [n]` · `REDO [n]` | Deshace o rehace operaciones (no píxeles). Una operación nueva borra lo rehacible. |
| `SAVE nombre.svg` | Nombre simple, sin carpetas: se guarda junto al programa. Con `-o` manda quien llama. |

Coordenadas: píxeles del documento, origen arriba a la izquierda, `y` hacia abajo, decimales redondeados a 0.001. Cada punto, incluidos los de control de las curvas, debe estar dentro de `[0,w] x [0,h]`.

Cambiar el estilo (`COLOR`, `WIDTH`, `FILL`, `CAP`, `JOIN`, `LAYER`) con un path abierto lo termina; el siguiente trazo empieza otro path en el cursor. Los IDs automáticos son `p<N>`, con N = posición del path en el documento; `p<N>` y `layer-*` están reservados.

### Rechazos (DENY)

Cualquier fallo aborta todo y no se emite nada: `DENY <CÓDIGO> line <n>: <detalle>`, salida 2 en la CLI.

`NO_CANVAS` `SECOND_CANVAS` `BAD_RANGE` `OUT_OF_CANVAS` `BAD_NUMBER` `BAD_ARITY` `UNKNOWN_OP` `UNKNOWN_COLOR` `BAD_COLOR` `BAD_NAME` `BAD_ARGS` `NO_PATH` `DUP_ID` `ID_ALREADY_SET` `RESERVED_ID` `UNUSED_ID` `UNDO_EMPTY` `REDO_EMPTY` `LINE_TOO_LONG` `TOO_MANY_OPS` (límite 20000).

## Salidas

- **SVG** con orden fijo: fondo, capas en orden de creación y paths en orden. Los colores con alfa salen como `stroke-opacity`/`fill-opacity`.
- **Traza** (`--trace t.json`): por operación, `seq`, `line`, `op`, `args`, `cursor`, `pen`, `path` y número de paths.
- **Estado** (`check`, o `run --state`): JSON `isyvg.state.v1` con cursor, pluma, estilo, capas y, por path, `control_bbox`: la caja de los puntos y de los puntos de control, que siempre contiene la curva.

## Experimento: FLOW → ISyVG

`isyvg flow-trace traza.json [--scale K] -o salida.isyvg` convierte un `ExecutionTrace` de FLOW (`flow run --trace`, versión `flow-0.1+trace-1`) en un programa ISyVG: un path `particle-<pid>` por partícula. Solo lee el JSON: no importa ni ejecuta la VM de FLOW ni interpreta su ISA. Detalle y evidencia en `experiments/flow_trace/`.

## Pruebas

`tests/test_isyvg.py`:

- **G1** determinismo, también entre procesos.
- **G2** matriz de DENY, incluido que no se escriba ningún archivo.
- **G3** deshacer y rehacer.
- **G4** SVG de referencia (`tests/golden/`).
- **G5** SVG válido con IDs únicos.
- **G7** adaptador de FLOW con `tests/fixtures/vortex.trace.json`, copiado byte a byte de FLOW (SHA-256 en `SHA256SUMS.txt`).

`tests/test_escenas.py` (hacen falta numpy y Pillow): el vocabulario, los casos del corpus, el registro de fallos y que la guía solo enseñe cosas que funcionan. Las que pintan de verdad se saltan solas; `ISYVG_FOTO=1` las corre.

`tests/test_pelo_vivo.py`: el vaivén de un mechón contra la teoría, que el pelo se quede atrás, se levante en una caída, se aplaste y vuelva, y que una bola peluda se hunda hasta donde su pelo la sostiene.

`tests/test_pelo.py` y `tests/test_animal.py`: la caída del pelo contra la ecuación de una varilla que se dobla por su peso, que los mechones no atraviesen nada, y que el gato tenga forma de gato y no lleve remolino en el lomo.

`tests/test_gates_external.py` (se saltan solos si faltan `../FLOW`, `../FlowSight` o ImageMagick; rutas configurables con `ISYVG_FLOW_REPO` e `ISYVG_FLOWSIGHT_REPO`):

- **G6** paridad con `flow paint`. Rasterizando con ImageMagick (MSVG, `+antialias`), las rectas horizontales, verticales y a 45° son idénticas píxel a píxel a las de Bresenham. En otras pendientes, el raster de ISyVG contiene todos los píxeles de Bresenham y además los que cubre el grosor geométrico. Hecho medido: el renderer MSVG de ImageMagick 6.9.12 pone el centro del píxel en coordenadas enteras, no en .5 como supone el estándar SVG, así que con otro rasterizador puede hacer falta un desfase de 0.5.
- **G8** percepción: FlowSight indexa el PNG rasterizado y encuentra cada trazo dentro de su `control_bbox` (crecida medio grosor, IoU ≥ 0.9).

## Origen

Diseño y matriz de reutilización: `ISyCo/docs/audits/ISYVG_REUSE_AUDIT_20261211.md`.

## Licencia

MIT. Ver `LICENSE`.
