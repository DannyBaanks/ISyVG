# ISyVG: notas para agentes

- Python 3.10+, sin dependencias en el núcleo. Pruebas: `python3 -m pytest -q` (deben pasar todas antes de commitear).
- Invariantes: DENY sin salida parcial; mismo programa = mismos bytes (sin reloj, sin azar, decimales a 0.001 con ROUND_HALF_EVEN); orden fijo de elementos y atributos en el SVG.
- Si cambias el formato del SVG a propósito, regenera `tests/golden/casa.svg` y explica el cambio en el commit; nunca ajustes el golden para tapar una regresión.
- El adaptador FLOW (`isyvg/adapters/flow_trace.py`) es un experimento: solo lee trazas JSON. No importes la VM de FLOW ni copies su ISA aquí.
- No metas conteos ni PASS escritos a mano en la documentación: salen de correr las pruebas.
