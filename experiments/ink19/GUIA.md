```bash
bash run.sh "$HOME/Vídeos/Pasillo-19/MangaDetail-v1"
```

**Regla de oro** — el destino debe ser nuevo. Cambia el sufijo si ya existe. El lanzador se detiene si encuentra esa carpeta. Ejecuta desde `experiments/ink19` en ISyVG. La variante se activa únicamente con este lanzador.

### Reproducir el plano

La primera orden genera los videos y guarda la ejecución completa en `run.log`. Este es el fragmento de salida del control de video.

```text
visible 288 of 288
frame gaps [540.144, 518.44, 461.464, 381.868, 293.062, 177.194, 69.099, 13.133, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 4.717, 19.236, 43.555, 75.549, 109.569, 135.636, 152.862, 168.902, 182.954]
B {'width': 1280, 'height': 720, 'r_frame_rate': '24/1', 'duration': '1.000000', 'nb_read_frames': '24'}
AB {'width': 2560, 'height': 720, 'r_frame_rate': '24/1', 'duration': '1.000000', 'nb_read_frames': '24'}
clean {'width': 1280, 'height': 720, 'r_frame_rate': '24/1', 'duration': '1.000000', 'nb_read_frames': '24'}
track {'width': 1280, 'height': 720, 'r_frame_rate': '24/1', 'duration': '1.000000', 'nb_read_frames': '24'}
+ echo exit=0
exit=0
```

Abre primero `blind.png`. Las columnas muestran aproximación, carga y retroceso. Elige en cuál fila se entiende mejor dónde toca el diente y cómo cede la pata. Después abre `AB.mp4` con la base a la izquierda y el ensayo a la derecha. Hay dos cuadros de destello. Para ver las poses sin destellos usa `clean.mp4`. Los cuatro clips son mudos.

`B.mp4` muestra el acabado. `track.mp4` señala pelo en cian, queratina en ámbar y metal en rosa. `stages-HD.png` se lee de izquierda a derecha y de arriba abajo, desde el original hasta la luz final, pasando por la estructura y los materiales. `editable-253/camera.svg` conserva el encuadre. `frame.isyvg` es el programa y `full.svg` la salida exacta del núcleo.

### Comprobar anclajes y archivos editables

```bash
python3 validate.py "$HOME/Vídeos/Pasillo-19/MangaDetail-v1"
```

```text
fur-digit0 minimum root contrast 255
fur-digit1 minimum root contrast 254
fur-digit2 minimum root contrast 253
fur-digit3 minimum root contrast 201
keratin-0 minimum root contrast 13
keratin-1 minimum root contrast 245
keratin-2 minimum root contrast 240
keratin-3 minimum root contrast 216
wear-lower-0 minimum root contrast 255
wear-lower-1 minimum root contrast 255
wear-upper-0 minimum root contrast 255
wear-upper-1 minimum root contrast 255
maximum root error 0.006650499960718716
shifted emitted root rejected: fur-digit1 geometry mismatch
editable f253 matches release
```

### Mediciones de esta ejecución

| Indicador | A mediana | A máximo | B mediana | B máximo |
|---|---:|---:|---:|---:|
| Operaciones | 4602.5 | 5281 | 13096.5 | 13647 |
| Bytes de SVG | 140827.5 | 161081 | 473862.0 | 491755 |
| Tiempo en ms | 78.857 | 93.321 | 186.222 | 197.842 |

La memoria pico del proceso fue de 123996 KiB para A y 138048 KiB para B. Se usó un proceso por pasada. El tiempo excluye la codificación. Los JSON A y B detallan los costos por familia y cuadro.

| Salida | Interpretación |
|---|---|
| exact program/SVG/BGR match | La pasada coincidió por índice en las tres huellas. |
| shifted emitted root rejected | El desplazamiento artificial activó el control. |
| mismatch | Conserva el directorio y revisa el primer índice informado. |
| DENY TOO_MANY_OPS | Es esperado en el control negativo. Fuera de esa prueba hay que reducir detalle. |

### Trampas

Los índices empiezan en cero. El brillo y el grano modifican los píxeles. Compara las huellas antes de codificar. El contraste de las marcas mide visibilidad geométrica en la vista limpia. Para evaluar legibilidad mira las tiras a su tamaño original. No hace falta activar la variante para reproducir el corto anterior.
