# ADR 0001: escena v0 (objetos, timeline, parallax 2.5D) sobre el núcleo

Estado: prototipo local en rama `feat/scene-v0` (sin push). Fecha: 2026-12-11.

## Contexto
El núcleo ISyVG es un intérprete determinista de órdenes de pluma. Para animar
hay que regenerar a mano cada frame. Este ADR fija el primer incremento:
objetos reutilizables, instancias con transformación, una línea de tiempo y
profundidad por parallax. Pinceles y 3D quedan fuera.

## Decisión
- Módulo nuevo `isyvg/scene.py`, Python puro. Compila cada frame a un
  programa ISyVG de texto que pasa el núcleo sin cambios.
- El núcleo (`core.py`, `svg.py`), sus órdenes, redondeo, DENY atómico y el
  golden `tests/golden/casa.svg` no se tocan (hash idéntico a `main`).
- Símbolo = lista de formas en coordenadas locales. Instancia = pivote,
  rotación (grados), escala, traslación, capa y profundidad `z` en [0, 1].
- Pista = valor sobre un bucle `t` en [0, 1], interpolación lineal, o
  constante si tiene una sola clave. Un bucle debe cerrar: valor(0) = valor(1).
- Parallax: cada instancia se desplaza `camera * z`. Lo lejano (z bajo) se
  mueve menos.
- Orden: las instancias se dibujan de lejos a cerca (z creciente, estable por
  índice). Eso es solo orden de pintado; no hay z-buffer.
- Fallo cerrado: cualquier error lanza `SceneError` con código; no se emite
  nada. Los límites son `MAX_INSTANCES`, `MAX_SHAPES`, `MAX_SEGMENTS`.

## Límites (qué no hace)
- Sin oclusión real ni z-buffer: la profundidad es orden de pintado más parallax.
- Sin anidamiento de símbolos (instancias dentro de instancias): no hay ciclos
  posibles, y no se prueba resolución de referencias.
- Sin pinceles (ancho variable, dispersión, gradientes): M4 no empezado.
- Sin 3D: no hay mallas, proyección ni cámara en perspectiva.
- Las pistas son lineales. No hay easing ni keyframes con tangentes.
- Los colores transparentes siguen dependiendo del rasterizador (ver README:
  MSVG ignora la opacidad). El SVG la conserva.

## Gates y evidencia
Comando: `PYTHONPATH=. python3 -m pytest -q -p no:cacheprovider`.
Las pruebas de escena están en `tests/test_scene.py`; los G6/G8 de
`tests/test_gates_external.py` siguen en la suite y no se saltaron en esta sesión.

- M0 baseline: HEAD `b0b9932` en `main`; antes del cambio, 71 pasaban.
- M1 instancias y transformaciones: DEMOSTRADO. Pruebas de identidad,
  independencia de instancias, rotación/escala respecto al pivote y rechazos
  (símbolo inexistente, ID duplicado, profundidad fuera de rango, no finito,
  escala no positiva, pista sin objetivo, clave fuera de orden, bucle no cerrado,
  presupuesto de instancias). Cada frame pasa `isyvg.run`.
- M2 timeline: DEMOSTRADO. Interpolación lineal en extremos y en medio;
  continuidad del bucle (el paso último→primero no supera los pasos internos);
  mismos bytes en dos procesos con `PYTHONHASHSEED` distinto; índice de frame
  fuera de rango rechazado.
- M3 profundidad: DEMOSTRADO para parallax. Con cámara en 30, el desplazamiento
  de z=1 es 5 veces el de z=0.2. Orden de pintado estable; la geometría del
  símbolo no cambia al generar frames.
- M4 pinceles: NO_DEMONSTRADO (no empezado).
- M5 3D real: NO_DEMONSTRADO (fuera de alcance de este incremento).

Medidas (demo de 24 frames, 640x400, máquina de desarrollo):
- Compilar un frame a texto ISyVG: p50 4.6 ms, p95 4.8 ms, unos 43.5 KB por programa.
- `isyvg run` por frame, incluido el arranque de Python: p50 49 ms, p95 55 ms.
Estos números salen de una ejecución puntual; no son un benchmark repetido.

## Demo
`examples/scene_demo.py OUT_DIR [FRAMES]` escribe programas por frame: un
símbolo de árbol instanciado tres veces (una lejana y dos cercanas), una nube
en bucle, una cresta de suelo a profundidad 0, doce pétalos con movimiento
en bucle y una cámara que oscila. Los frames se renderizan con `isyvg run`.
