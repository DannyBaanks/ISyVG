# ISyVG

Pluma vectorial programable y determinista: un programa de texto se convierte en SVG.

Funciona como una pizarra mágica: el modelo (o una persona) conoce el tamaño del lienzo y mueve una pluma con órdenes explícitas: mover el cursor, subir o bajar la pluma, rectas, curvas, color, grosor, capas, IDs, deshacer y rehacer. No hay IA ni visión dentro: solo un intérprete exacto.

Hereda el contrato del pincel raster de FLOW (`FLOW/flow/paint/painter.py`): si algo falla, se rechaza el programa entero sin escribir nada, y el mismo programa produce siempre los mismos bytes.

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

## Uso rápido

```bash
pip install -e .            # sin dependencias; pytest para las pruebas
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
| `SAVE nombre.svg` | Dice dónde guardar; lo escribe quien llama. |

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

`tests/test_gates_external.py` (se saltan solos si faltan `../FLOW`, `../FlowSight` o ImageMagick; rutas configurables con `ISYVG_FLOW_REPO` e `ISYVG_FLOWSIGHT_REPO`):

- **G6** paridad con `flow paint`. Rasterizando con ImageMagick (MSVG, `+antialias`), las rectas horizontales, verticales y a 45° son idénticas píxel a píxel a las de Bresenham. En otras pendientes, el raster de ISyVG contiene todos los píxeles de Bresenham y además los que cubre el grosor geométrico. Hecho medido: el renderer MSVG de ImageMagick 6.9.12 pone el centro del píxel en coordenadas enteras, no en .5 como supone el estándar SVG, así que con otro rasterizador puede hacer falta un desfase de 0.5.
- **G8** percepción: FlowSight indexa el PNG rasterizado y encuentra cada trazo dentro de su `control_bbox` (crecida medio grosor, IoU ≥ 0.9).

## Origen

Diseño y matriz de reutilización: `ISyCo/docs/audits/ISYVG_REUSE_AUDIT_20261211.md`.

## Licencia

MIT. Ver `LICENSE`.
