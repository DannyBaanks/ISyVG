```bash
python3 render.py build/release --verify --jobs 4
```

```text
96
192
288
384
480
576
verified 576 unique BGR 576 max ops 9159 manifest 951d29698cb017e326a2e238e7e65b8a221b87d809d9630d30715c9b0d39fa65
```

**Regla de oro** — Usa una carpeta nueva para cada render. La verificación lee la carpeta ya generada. Conservar el manifiesto permite detectar cambios incluso en un solo píxel.

Ejecuta los comandos desde `experiments/aisle19` en ISyVG. El primero verifica la copia local que ya generamos. Si partes de un clon limpio, empieza por generar la película. Se usan Python, NumPy, OpenCV, SciPy, librsvg, Cairo, FFmpeg y ffprobe en Linux. Las versiones probadas están en `evidence/host.log`.

### Generar ambos videos

```bash
python3 render.py build/release --jobs 6
```

```text
96
192
288
384
480
576
pasillo19.mp4 {'r_frame_rate': '24/1', 'duration': '24.000000', 'nb_frames': '576'}
pasillo19-manga.mp4 {'r_frame_rate': '24/1', 'duration': '24.000000', 'nb_frames': '576'}
rendered 576 unique BGR 576 max ops 9159 manifest 951d29698cb017e326a2e238e7e65b8a221b87d809d9630d30715c9b0d39fa65
```

Abre `pasillo19.mp4` en la carpeta de salida para la película horizontal. El archivo `pasillo19-manga.mp4` coloca debajo la tira de tinta hecha con los dibujos del corto. Hay destellos breves en los impactos. En esta máquina también están en `~/Vídeos/Pasillo-19/`.

### Comprobar audio, video y el control de un bit

```bash
python3 audit.py build/release
```

```text
unique programs, SVGs, pixel buffers 576 576 576
total commands 3214075
pasillo19.mp4 full decode OK 576 24/1 24.000000 24.000000
pasillo19-manga.mp4 full decode OK 576 24/1 24.000000 24.000000
isolated 253 matched, single-bit pixel change rejected
```

### Sacar un cuadro editable

```bash
python3 inspect_frame.py 253 build/impacto
```

```text
253 bc9e738f96445b91bf813938042d808f0836752c9495961643cf4cdea8b2d7d4 6d2b661be8d1027188847403d1b1295ea2674ab1b1e762cee247b94b6332dd1d d0ad5869a10ed456fb846311a0c36a1a7d0921e8d57d6c5ed3682516009907fa
```

Abre `camera.svg` para ver el encuadre vectorial. El archivo `frame.isyvg` contiene las órdenes y `full.svg` es la salida completa del intérprete. El PNG incluye los efectos de luz y grano. Para modificar poses usa `cast.py`, para tiempo y cámara usa `movie.py` y para el sonido usa `score.py`.

| Salida | Qué hacer |
|---|---|
| rendered | Reproduce ambos MP4 y compara los tiempos. |
| verified | Las tres huellas de cada cuadro coinciden en esta máquina. |
| mismatch | Inspecciona el cuadro indicado y compara las versiones de las dependencias. |
| FileExistsError | Elige una carpeta nueva para generar o extraer. |
| Timing mismatch | Revisa la tasa de fotogramas de ambas entradas de FFmpeg. |

### Trampas

La tira de manga necesita una frecuencia explícita. Si se omite, FFmpeg puede repetir cuadros al apilarla. El SVG completo usa espacio fuera de cámara. Para comparar con la película utiliza la vista recortada. Los píxeles se comprueban antes de comprimir el video. La compresión H.264 cambia el color de algunos píxeles.
