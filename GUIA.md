# Guía rápida (para usarlo a mano)

1. Escribe un archivo `dibujo.isyvg`. La primera línea es `CANVAS ancho alto`; luego mueve la pluma con `MOVE`, `LINE`, `QUAD` o `CURVE` (puedes partir de `examples/casa.isyvg`).
2. Comprueba dónde quedó la pluma y qué hay dibujado, sin abrir imágenes: `python3 -m isyvg.cli check dibujo.isyvg`.
3. Genera el SVG: `python3 -m isyvg.cli run dibujo.isyvg -o dibujo.svg` y ábrelo en el navegador.
4. Si sale `DENY CÓDIGO line N`, corrige esa línea: no se escribió nada. La tabla de códigos está en `README.md`.
5. ¿Te equivocaste en un trazo? Añade `UNDO` (o `UNDO 3`) en vez de borrar líneas; `REDO` lo recupera.

Para ver una ejecución de FLOW como dibujo: `python3 -m isyvg.cli flow-trace traza.json -o flow.isyvg` y luego el paso 3.

## Mesa de luz

```bash
python3 -m isyvg.cli lightbox guia.png --trace --frames 12 -o Mesa.html
```

```text
OK Mesa.html
```

Usa el paquete con el extra opcional `lightbox` o trabaja desde el repositorio con Pillow, NumPy y OpenCV instalados. El núcleo sigue funcionando sin esas bibliotecas. Sustituye `guia.png` por tu imagen PNG, JPEG o WebP. Elige un nombre de salida nuevo. Abre el HTML en el navegador. Todo se ejecuta en local.

Con `--trace`, **Calca** contiene contornos de tinta binaria sobre papel blanco. Sin esa opción la hoja comienza vacía. **Comparar** muestra el original al lado. **Superponer** lo coloca sobre el dibujo y el deslizador regula la opacidad. Puedes desactivar la guía azul para ver los tonos originales. Dibuja en el lienzo con el ratón o lápiz. Deshacer y rehacer actúan sobre tus trazos del cuadro actual. Los dibujos de entrada quedan bloqueados y puedes ocultar sus capas.

Para trabajar con dos bocetos y una secuencia de dibujos ya preparada usa la misma resolución en todas las entradas. Este ejemplo se ejecutó desde la carpeta de la prueba de poses, con ISyVG en PYTHONPATH.

```bash
python3 -m isyvg.cli lightbox Anatomia/A.png --end Anatomia/B.png --fps 10 --ink Anatomia/[0-9][0-9].isyvg -o Entrega/Poses.html
```

```text
OK Entrega/Poses.html
```

El patrón numérico evita incluir en la secuencia trazos de prueba guardados en la misma carpeta. **A** y **B** fijan la referencia. **Seguir cuadro** mezcla las dos guías según la posición temporal. Esa mezcla sirve para orientar el dibujo. El artista o un programa aporta las poses intermedias. Con **Anterior** y **Siguiente** se ven los dibujos vecinos en otros colores. **Animar** oculta la referencia superpuesta y el papel cebolla durante la reproducción. El número visible comienza en uno. Las flechas permiten cambiar de cuadro.

| Control | Archivo |
|---|---|
| Guardar mesa | HTML editable con las referencias incrustadas, los dibujos y tus trazos. Guárdalo antes de cerrar. |
| PNG | Dibujo actual al tamaño del lienzo. |
| Exportar .isyvg | Programa de tinta actual sin guías ni instrucciones SAVE. |
| Secuencia | JSON con la cadencia en `fps` y los programas en `frames`. Cada elemento se puede leer con `isyvg.run`. |

Las últimas tres exportaciones incluyen todas las capas de dibujo, aunque estén ocultas. Las guías quedan fuera. La calca puede reproducir partes reconocibles de la referencia. Revisa el material antes de compartirlo.

| Mensaje | Qué hacer |
|---|---|
| OK | Abre el HTML indicado. |
| DENY | Revisa la operación y la línea del dibujo de entrada. |
| ERROR trace over budget | Recorta el panel o aumenta `--min-area` o `--tolerance`. Un umbral distinto con `--threshold` permite separar tinta y papel. |
| ERROR frame and reference sizes differ | Ajusta CANVAS al tamaño de la guía. |
| ERROR con File exists | Cambia el nombre de salida. La mesa existente queda intacta. |

El comando admite una base repetida con `--frames` o una lista ordenada con `--ink`. Una calca detallada deja menos espacio para la pluma. La mesa avisa si el trazo nuevo supera el límite por programa. Para crear una mesa desde Python, `isyvg.lightbox.lightbox` recibe los bytes de referencia, una secuencia de textos ISyVG y, opcionalmente, `end`, `frames`, `fps` e `initial`. El índice inicial de Python comienza en cero.
