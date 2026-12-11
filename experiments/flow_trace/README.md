# Experimento flow_trace: trayectorias de FLOW como trazos ISyVG

Pregunta: ¿se puede dibujar una ejecución de FLOW como vectores sin tocar la VM ni su ISA?

- Entrada: `tests/fixtures/vortex.trace.json`, copia byte a byte de `FLOW/vortex.trace.json` (sha256 `9e00fa88…f666`; FLOW `master` `3e1390938e5d`).
- Programa: `isyvg flow-trace tests/fixtures/vortex.trace.json -o experiments/flow_trace/vortex.isyvg` (escala 8, lienzo 512x512).
- Render: `isyvg run experiments/flow_trace/vortex.isyvg -o experiments/flow_trace/vortex.svg --trace experiments/flow_trace/vortex.ops.json`.
- Resultado [OBS 2026-12-11]: 8 paths `particle-0..7`, 40 segmentos = 40 eventos `PARTICLE_MOVE`, 0 puntos fuera del lienzo. Hashes en `SHA256SUMS.txt`. Lo verifica la prueba G7.

Límites: solo usa `PARTICLE_SPAWN` y `PARTICLE_MOVE`. No dibuja instrucciones, muertes ni `SPLIT` como eventos propios, y el color por partícula es una paleta de ISyVG, no la de FLOW. No afirma nada sobre la semántica de FLOW.

Para deshacerlo, borra `isyvg/adapters/flow_trace.py`, el subcomando `flow-trace` de `isyvg/cli.py`, las pruebas `test_g7_*` y esta carpeta.
