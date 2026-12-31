# ISyVG

Describe una escena 3D en JSON y genera una foto o un video. Elige los materiales, la luz y la cámara. ISyVG calcula cómo cae el pelo, cuánto rebota una pelota, hasta dónde se hunde una naranja en un cojín, por dónde sube el vapor de una taza y hasta dónde llega el agua de un vaso que se vuelca.

<p align="center">
  <a href="examples/escenas/gato_cara.json"><img src="docs/escenas/img/gato_cara.jpg" width="390" alt="Primer plano de un gato atigrado con bigotes blancos y pelo corto"></a>
  <a href="examples/escenas/video/peluda_que_cae.json"><img src="docs/escenas/img/peluda_que_cae.gif" width="390" alt="Una pelota peluda roza un cojín mientras una naranja cae sobre él y comprime las fibras"></a>
</p>

[Retrato del gato](examples/escenas/gato_cara.json) · [Pelaje en movimiento](examples/escenas/video/peluda_que_cae.json) · [Vapor, humo y niebla](#vapor-humo-y-niebla) · [Agua](#agua) · [Tela y viento](#tela-y-viento) · [Antes y después (MP4)](docs/escenas/img/pelaje_antes_y_despues.mp4) · [Generar una foto](#generar-una-foto) · [Simular un video](#simular-un-video)

## Pelaje y gravedad

En la [caída de la pelota turquesa](docs/escenas/img/peluda_que_cae.mp4), fíjate en cómo se aplasta el pelo contra la mesa y vuelve a levantarse. Cuando la pelota se detiene, se reduce el parpadeo entre las hebras. El [antes y después](docs/escenas/img/pelaje_antes_y_despues.mp4) muestra el cambio en el GIF a velocidad normal y repite el choque de cerca a media velocidad.

En el [gato gris](examples/escenas/gato_gris.json), cada zona del cuerpo determina en qué dirección crece el pelo. En las [tres esferas](examples/escenas/pelaje.json) solo cambian el largo y el peso de las hebras. Fíjate en cómo cae el pelo largo al aumentar el peso de 0.3 a 4.

<p align="center">
  <a href="examples/escenas/gato_gris.json"><img src="docs/escenas/img/gato_gris.jpg" width="390" alt="Gato gris de pelo largo junto a una taza turquesa con leche"></a>
  <a href="examples/escenas/pelaje.json"><img src="docs/escenas/img/pelaje.jpg" width="390" alt="Tres esferas con pelo corto, largo ligero y largo pesado, de izquierda a derecha"></a>
</p>

### ¿Qué cambia al estabilizar el video?

Probamos tres filtros de Qwen4, DeepSeek V4.1 Flash y GLM 5.3 sobre los mismos cuadros de Blender. GLM redujo más el parpadeo entre los tres, pero deformó el borde de la pelota en el choque. Qwen conservó mejor la silueta y redujo parte del ruido. DeepSeek apenas cambió la toma. ISyVG usa su propio filtro, que también puedes comparar en el visor.

[Comparar los tres filtros (MP4)](docs/escenas/img/pelaje_modelos.mp4) · [Descargar el visor interactivo](docs/escenas/visor-pelaje.html?raw=true) · [Ver el método y los resultados](docs/escenas/PELAJE.md)

<details>
<summary>Ver el choque y el parpadeo del pelo en reposo</summary>

![El choque de la pelota en el original y en cada filtro. Abajo, los cambios entre cuadros resaltan las hebras que parpadean.](docs/escenas/img/pelaje_impacto.png)

</details>

## Vapor, humo y niebla

En la [naranja que cae en la niebla](examples/escenas/video/naranja_en_la_niebla.json) la fruta empuja el aire, la niebla se abre y queda un remolino donde rodó. Mírala en grande en el [MP4](docs/escenas/img/naranja_en_la_niebla.mp4).

<p align="center">
  <a href="examples/escenas/video/naranja_en_la_niebla.json"><img src="docs/escenas/img/naranja_en_la_niebla.gif" width="480" alt="Una naranja cae y abre un hueco en la niebla que cubre la mesa"></a>
</p>

En la escena solo se dice la causa. `"caliente": true` en una [taza servida](examples/escenas/vapor.json) saca vapor, `"apagada": true` en una [vela](examples/escenas/humo.json) suelta un hilo de humo y `"niebla": "baja"` echa niebla fría sobre la mesa. ISyVG calcula cómo se mueve el aire: lo tibio sube, lo frío corre pegado a la mesa y todo rodea lo que encuentra. El vapor se desvanece donde el aire ya no guarda gotas.

<p align="center">
  <a href="examples/escenas/vapor.json"><img src="docs/escenas/img/vapor.jpg" width="390" alt="Vapor que sube y se enreda sobre una taza de café"></a>
  <a href="examples/escenas/humo.json"><img src="docs/escenas/img/humo.jpg" width="390" alt="Hilo de humo de una vela recién apagada"></a>
</p>

```bash
python3 -m isyvg.escenas foto examples/escenas/vapor.json -o vapor.png
python3 -m isyvg.escenas video examples/escenas/video/naranja_en_la_niebla.json -o toma-niebla
```

## Agua

En el [vaso que se vuelca](examples/escenas/video/vaso_que_se_vuelca.json) una bola de acero golpea el vidrio. El agua salpica, corre por la madera y se junta en un charco que refleja la ventana. En la [naranja al agua](examples/escenas/video/naranja_al_agua.json) la fruta se hunde, sube y se queda flotando. Míralos en grande en los MP4 del [vaso](docs/escenas/img/vaso_que_se_vuelca.mp4) y la [naranja](docs/escenas/img/naranja_al_agua.mp4).

<p align="center">
  <a href="examples/escenas/video/vaso_que_se_vuelca.json"><img src="docs/escenas/img/vaso_que_se_vuelca.gif" width="390" alt="Una bola de acero vuelca un vaso y el agua se derrama sobre la mesa hasta formar un charco"></a>
  <a href="examples/escenas/video/naranja_al_agua.json"><img src="docs/escenas/img/naranja_al_agua.gif" width="390" alt="Una naranja cae en un cuenco turquesa lleno de agua, salpica y se queda flotando"></a>
</p>

En la escena solo se escribe `"contenido": "agua"`. Si algo toca el recipiente, el líquido se mueve con su propio peso; si nada lo toca, se queda como está dibujado. También sirve con `cafe`, `te` y `leche`. Para que algo caiga en un cuenco lleno usa `"dentro"` con `"movimiento": "cae"`.

```bash
python3 -m isyvg.escenas video examples/escenas/video/vaso_que_se_vuelca.json -o toma-vaso
```

Blender pinta estos videos y tardan bastante más que los demás. Empieza sin `--calidad`, que usa menos partículas y un cuadro chico. El método y lo que falta están en [cómo se mueve un líquido](docs/escenas/DISENO.md#un-líquido-que-se-mueve).

## Tela y viento

En el [gato en la ventana](examples/escenas/ventana/) un solo aire infla la cortina, rodea al gato y le mueve el pelo. La tela también frena al viento. El gato sigue la orilla de la cortina con la mirada y nadie lo anima. Míralo en grande en el [MP4](docs/escenas/img/gato_en_la_ventana.mp4).

<p align="center">
  <a href="examples/escenas/ventana/README.md"><img src="docs/escenas/img/gato_en_la_ventana.gif" width="480" alt="Un gato gris sentado en una ventana abierta de noche mientras el viento infla la cortina"></a>
</p>

Por ahora es un ejemplo con su propio código: la cortina y la ventana todavía no se piden en el JSON.

## Materiales y luz

La [luz de una vela](examples/escenas/noche.json) ilumina el barro y las cubiertas de los libros. En la [escena de estudio](examples/escenas/metales.json), observa los reflejos en el cobre y el oro, y cómo el vidrio distorsiona la imagen del mármol.

<p align="center">
  <a href="examples/escenas/noche.json"><img src="docs/escenas/img/noche.jpg" width="390" alt="Una vela encendida ilumina dos libros y una taza de barro"></a>
  <a href="examples/escenas/metales.json"><img src="docs/escenas/img/metales.jpg" width="390" alt="Cubo de cobre, esfera de oro y bola de vidrio sobre un cilindro de mármol"></a>
</p>

La [escena al atardecer](examples/escenas/dorada.json) muestra el té a través del vidrio. En la [caída de la naranja](examples/escenas/video/naranja_que_cae.json), la cámara conserva el encuadre desde que se suelta la fruta hasta que deja de rodar.

<p align="center">
  <a href="examples/escenas/dorada.json"><img src="docs/escenas/img/dorada.jpg" width="390" alt="Botella de té, cuenco con leche y naranja sobre mármol bajo luz dorada"></a>
  <a href="examples/escenas/video/naranja_que_cae.json"><img src="docs/escenas/img/naranja_que_cae.gif" width="390" alt="Una naranja rebota sobre la mesa de madera y rueda hasta el libro azul"></a>
</p>

## Generar una foto

Cada imagen de la galería abre el JSON que la generó. Para reproducir el retrato, instala Python 3.10 o posterior y [Blender](https://www.blender.org/download/). Desde la raíz del repositorio, con un entorno virtual activo, ejecuta lo siguiente.

```bash
python3 -m pip install -e ".[escenas]"
python3 -m isyvg.escenas revisar examples/escenas/gato_cara.json
python3 -m isyvg.escenas foto examples/escenas/gato_cara.json -o retrato.png
```

`revisar` comprueba el encuadre y la visibilidad antes de renderizar. En [gato_cara.json](examples/escenas/gato_cara.json), los campos `camara` y `foco` encuadran la cara del gato.

```json
{
  "escena": "cara de gato",
  "lugar": "mesa_madera",
  "luz": "estudio",
  "camara": "detalle",
  "foco": "gato",
  "cosas": [{"pieza": "gato", "color": "#c9803a", "giro": 8}]
}
```

Prueba a cambiar `"luz": "estudio"` por `"luz": "dorada"` y guarda la segunda foto con otro nombre. Consulta `python3 -m isyvg.escenas palabras` para ver las piezas, las medidas, los materiales y las cámaras disponibles.

## Simular un video

[Rapier](https://rapier.rs) calcula el movimiento y los contactos. Instala sus dependencias con Bun desde la raíz del repositorio. Si trabajas con Node.js, ejecuta `npm install` dentro de `isyvg/escenas/motor` en lugar del paso con Bun.

```bash
(cd isyvg/escenas/motor && bun install)
python3 -m isyvg.escenas video examples/escenas/video/peluda_que_cae.json --sin-pintar
```

Con `--sin-pintar` puedes revisar los instantes de contacto antes de gastar tiempo en los cuadros. Si se mueve un líquido, también eso tarda unos minutos; con Node va al doble de rápido que con Bun, así que ISyVG usa Node cuando está instalado. Para generar el video instala también FFmpeg y usa una carpeta de salida nueva. Al reutilizarla se reemplazan los cuadros de la toma anterior.

```bash
python3 -m isyvg.escenas video examples/escenas/video/peluda_que_cae.json -o toma-pelaje --gif
```

La carpeta contiene los PNG, el MP4, el GIF y `acta.json`, que registra las posiciones, los contactos y la energía. En una pieza con `"material": "pelaje"`, las hebras se retrasan por inercia, se comprimen al tocar otra superficie y recuperan su forma al separarse.

La [estabilización del pelaje](docs/escenas/DISENO.md#el-pelo-que-se-mueve) se aplica automáticamente antes de guardar los PNG. ISyVG compara cuadros vecinos para reducir el ruido de Cycles en las zonas quietas. Cuando detecta movimiento, corta la mezcla para conservar los bordes. El GIF usa un patrón de puntos fijo para que el fondo permanezca estable. La simulación y los contactos se calculan antes de estos pasos.

### El gato que mira

En el [gato que mira](examples/escenas/video/gato_que_mira.json) nadie anima al gato. La naranja cae y rueda, y él la nota: primero se le van los ojos, luego voltea la cabeza, las orejas buscan el golpe y la cola se mueve más mientras más le interesa. Si no pasa nada, respira, parpadea y mueve la cola despacio. En la escena solo se escribe `"pieza": "gato"`.

Sin indicar calidad, el video sale en 640 × 400 para revisar rápido el movimiento. Para la versión final usa `--calidad fina`: 1600 × 1000, con hebras más delgadas. Tarda varias veces más.

<p align="center">
  <a href="examples/escenas/video/gato_que_mira.json"><img src="docs/escenas/img/gato_que_mira.gif" width="480" alt="Un gato atigrado sentado sigue con la mirada una naranja que rueda hasta una taza"></a>
</p>

### Elegir el motor

| Escena | Motor |
|---|---|
| Foto con pelaje, con algo que flota o en calidad normal o fina | Blender con Cycles en CPU |
| Las demás fotos rápidas (`--calidad rapida`) | Bob, con Blender de respaldo |
| Video con pelaje, con algo que flota o con un líquido que se mueve | Blender |
| Los demás videos | Bob |

Descarga [Bob](https://github.com/Bndrwe/bob/releases) por separado, verifica el binario con el archivo `SHA256SUMS` de la versión y colócalo en el `PATH`. Puedes indicar las rutas con `ISYVG_BOB` e `ISYVG_BLENDER`. Para fotos, `--motor` o `ISYVG_MOTOR` permiten elegir el motor. Los colores pueden variar entre motores. Usa `--hilos` para ajustar el uso de CPU.

### Alcance

El gato se queda sentado y en su lugar. El video también admite pelaje en objetos como esferas y cajas. Por ahora quedan fuera los platos y los cuadros. Los valores de masa, fricción y rebote son estimaciones. Solo se mueve un líquido por video, y no moja el pelaje.

### Diagnóstico

Si una escena se rechaza, `DENY` indica el campo y el motivo. Los avisos señalan, entre otras cosas, si un objeto quedó oculto o fuera del encuadre. El historial se guarda en tu equipo, en `~/.local/share/isyvg/fallos/` por defecto. Usa `python3 -m isyvg.escenas fallos` para consultarlo, `ISYVG_FALLOS` para cambiar de carpeta o `ISYVG_FALLOS=no` para desactivarlo.

[Escenas completas](examples/escenas/) · [Diseño del motor](docs/escenas/DISENO.md) · [Casos de prueba](docs/escenas/CORPUS.md)

## Referencia y pruebas

ISyVG también incluye una pluma vectorial determinista. La [guía de uso](GUIA.md) explica la pluma y la [mesa de luz sin conexión](GUIA.md#mesa-de-luz). El intérprete funciona con la biblioteca estándar de Python. Para la mesa de luz, instala el extra `lightbox`.

<details>
<summary>Lenguaje vectorial, códigos de rechazo y formatos de salida</summary>

### Lenguaje `.isyvg`

Una orden por línea. `#` al inicio de línea, o ` # ` después de una orden, es comentario (un color `#rrggbb` nunca lo es).

| Orden | Efecto |
|---|---|
| `CANVAS w h [#fondo]` | Obligatoria, primera y única. Lados enteros 1..8192. |
| `COLOR nombre #rrggbb[aa]` | Define un color y lo selecciona para el trazo. |
| `COLOR nombre` · `COLOR #hex` | Selecciona un color ya definido, o uno literal. |
| `WIDTH n` | Grosor del trazo, > 0 y <= el lado menor. Por defecto 1. |
| `FILL none\|color` | Relleno de los paths siguientes. Por defecto `none`. |
| `CAP butt\|round\|square` · `JOIN miter\|round\|bevel` | Terminaciones y uniones. Por defecto `round`. |
| `LAYER nombre` | Crea o selecciona una capa. El orden de dibujo es el de creación. Existe `base`. |
| `PEN down` · `PEN up` | Con la pluma abajo, `MOVE` dibuja. `PEN up` termina el path actual. |
| `MOVE x y` | Con la pluma arriba, mueve el cursor. Con la pluma abajo, dibuja una recta. |
| `LINE x y` | Recta desde el cursor, sin importar la pluma. |
| `QUAD cx cy x y` | Curva de Bézier cuadrática. |
| `CURVE c1x c1y c2x c2y x y` | Curva de Bézier cúbica. |
| `CLOSE` | Cierra el path actual. El cursor vuelve a su inicio. |
| `ID nombre` | Nombra el path actual o, si no hay, el siguiente. |
| `UNDO [n]` · `REDO [n]` | Deshace o rehace operaciones (no píxeles). Una operación nueva borra lo rehacible. |
| `SAVE nombre.svg` | Nombre simple, sin carpetas. Se guarda junto al programa. Con `-o` manda quien llama. |

Las coordenadas se miden en píxeles desde la esquina superior izquierda. El eje `y` apunta hacia abajo y los decimales se redondean a 0.001. Cada punto, incluidos los de control de las curvas, debe estar dentro de `[0,w] x [0,h]`.

Cambiar el estilo (`COLOR`, `WIDTH`, `FILL`, `CAP`, `JOIN`, `LAYER`) con un path abierto lo termina. El siguiente trazo comienza en la posición actual del cursor. Los IDs automáticos son `p<N>`, con N = posición del path en el documento. `p<N>` y `layer-*` están reservados.

### Rechazos (DENY)

Si una orden falla, la CLI devuelve `DENY <CÓDIGO> line <n>: <detalle>` y sale con código 2 sin emitir un dibujo parcial.

`NO_CANVAS` `SECOND_CANVAS` `BAD_RANGE` `OUT_OF_CANVAS` `BAD_NUMBER` `BAD_ARITY` `UNKNOWN_OP` `UNKNOWN_COLOR` `BAD_COLOR` `BAD_NAME` `BAD_ARGS` `NO_PATH` `DUP_ID` `ID_ALREADY_SET` `RESERVED_ID` `UNUSED_ID` `UNDO_EMPTY` `REDO_EMPTY` `LINE_TOO_LONG` `TOO_MANY_OPS` (límite 20000).

### Salidas

- **SVG** con el fondo, las capas y los trazos en orden de creación. Los colores con alfa salen como `stroke-opacity`/`fill-opacity`.
- **Traza** (`--trace`) con los campos `seq`, `line`, `op`, `args`, `cursor`, `pen`, `path` y número de paths.
- **Estado** (`check` o `run --state`) en formato JSON `isyvg.state.v1` con cursor, pluma, estilo, capas y, por trazo, `control_bbox`, la caja de los puntos y de los puntos de control, que siempre contiene la curva.

</details>

<details>
<summary>Cómo ejecutar las pruebas</summary>

Instala el extra `test` y ejecuta `python3 -m pytest -q`. Con el extra `escenas` se incluyen las pruebas de materiales, cámara, pelaje y movimiento. Para activar los renders reales usa `ISYVG_FOTO=1`. El comando `python3 -m isyvg.escenas corpus --motor bob` también comprueba los casos que requieren una imagen.

La suite comprueba el determinismo, los rechazos sin salida parcial, deshacer y rehacer, los archivos de referencia y los identificadores únicos. Las pruebas externas usan ImageMagick y los repositorios FLOW y FlowSight. Puedes indicar sus rutas con `ISYVG_FLOW_REPO` e `ISYVG_FLOWSIGHT_REPO`.

</details>

## Licencia

[MIT](LICENSE)
