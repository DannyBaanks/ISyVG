# Un gato en la ventana

Una noche con viento. El mismo aire infla la cortina, rodea al gato y le mueve el pelo. Al gato nadie lo anima: sigue con la mirada la orilla de la cortina.

[Ver el video](../../../docs/escenas/img/gato_en_la_ventana.mp4)

Este ejemplo no pasa por un JSON. Usa por dentro el aire, el gato, el pelo y los materiales de ISyVG, y agrega lo que les faltaba: la tela y un cuarto con ventana.

| Archivo | Qué hace |
|---|---|
| `tela.py` | La tela: casi no se estira, se dobla con nada y choca consigo misma |
| `viento.py` | El cuarto, las rachas de la calle y lo que se hacen la tela y el aire entre sí |
| `gato.py` | A dónde mira el gato y cómo se le mueve cada mechón |
| `pinta.py` | El cuarto y la noche en Blender, con dos cámaras: `cuarto` y `gato` |

## Correrlo

Desde la raíz del repositorio, con el extra `escenas` y `bpy` instalados:

```bash
python3 examples/escenas/ventana/viento.py sim
python3 examples/escenas/ventana/gato.py sim
python3 examples/escenas/ventana/pinta.py sim cuadros --cuales $(seq -s, 24 113)
python3 examples/escenas/ventana/pinta.py sim cuadros --cuales $(seq -s, 114 188) --toma gato
ffmpeg -framerate 24 -start_number 24 -i cuadros/cuadro_%03d.png -c:v libx264 -crf 17 -pix_fmt yuv420p ventana.mp4
```

Sin el módulo `bpy`, pinta con `blender -b --factory-startup --python examples/escenas/ventana/pinta.py -- sim cuadros --cuales 90`.

El viento toma unos diez minutos con cuatro hilos, y al final `sim` pesa alrededor de 1.5 GB. Para probar rápido usa una tela más gruesa: `viento.py sim --cuadros 24 --s 0.05 --n 8`. Los cuadros salen en 640 × 400; el video del repositorio usa `--ancho 1600`. Con `--gato 0` en `viento.py` y `pinta.py` queda la cortina sola, sin el paso de `gato.py`. `--tarjeta CUDA` pinta con una tarjeta de NVIDIA.

## Lo que falta

- La malla del aire es de 5 cm y no ve remolinos más chicos. Para el pelo se agregan de 4 a 14 cm, con un quinto del viento local. Ese quinto es una estimación.
- El pecho y las patas quedan tapados por el propio cuerpo y casi no se mueven.
- Para el viento y la tela el gato está quieto: no cuentan que voltee la cabeza ni que mueva la cola.
- El pelo no empuja a la tela ni al aire, y los mechones no chocan entre sí.
- La tela todavía se cruza consigo misma en algunos dobleces, y unos pocos hilos junto a la argolla de la orilla se estiran de más en las rachas.
- En la toma de cerca la cortina tapa la cámara un cuarto de segundo.
