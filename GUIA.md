# Guía rápida (para usarlo a mano)

1. Escribe un archivo `dibujo.isyvg`. La primera línea es `CANVAS ancho alto`; luego mueve la pluma con `MOVE`, `LINE`, `QUAD` o `CURVE` (puedes partir de `examples/casa.isyvg`).
2. Comprueba dónde quedó la pluma y qué hay dibujado, sin abrir imágenes: `python3 -m isyvg.cli check dibujo.isyvg`.
3. Genera el SVG: `python3 -m isyvg.cli run dibujo.isyvg -o dibujo.svg` y ábrelo en el navegador.
4. Si sale `DENY CÓDIGO line N`, corrige esa línea: no se escribió nada. La tabla de códigos está en `README.md`.
5. ¿Te equivocaste en un trazo? Añade `UNDO` (o `UNDO 3`) en vez de borrar líneas; `REDO` lo recupera.

Para ver una ejecución de FLOW como dibujo: `python3 -m isyvg.cli flow-trace traza.json -o flow.isyvg` y luego el paso 3.
