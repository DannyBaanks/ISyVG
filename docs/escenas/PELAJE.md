# Pelaje en video · El choque y el reposo

En [esta toma](../../examples/escenas/video/peluda_que_cae.json) una pelota turquesa cae sobre la mesa mientras una naranja comprime un cojín. Hay dos momentos que conviene mirar juntos. Al chocar, el pelo debe aplastarse y volver a levantarse. Al final, cuando los cuerpos están quietos, el muestreo de la luz todavía puede hacer que las hebras centelleen.

[Antes y después de ISyVG (MP4)](img/pelaje_antes_y_despues.mp4) · [Comparar los tres modelos (MP4)](img/pelaje_modelos.mp4) · [Descargar el visor sin conexión](visor-pelaje.html?raw=true)

Para ver la diferencia cuadro a cuadro, guarda el visor como HTML y ábrelo en un navegador con soporte para H.264. Pulsa **Choque** y avanza con las flechas. Luego pulsa **Reposo** y selecciona **Cambios entre cuadros ×8**. Las zonas más claras son las que más cambian. El visor incluye los MP4 y funciona sin servidor.

## Qué ocurrió en esta escena

![Fila superior, contacto de la pelota con la mesa. Fila inferior, variación media del pelo en reposo amplificada ocho veces.](img/pelaje_impacto.png)

**Qwen4** conservó la silueta con una reducción moderada del parpadeo. **DeepSeek** fue el que menos alteró el choque, aunque apenas redujo la estática. **GLM** redujo más el parpadeo entre los tres, pero en el cuadro 05 se pierde parte del borde inferior de la pelota.

Los porcentajes muestran cuánto disminuyó la variación del color en el pelo turquesa respecto del original en cada formato. La última columna mide el desplazamiento máximo del centro del color turquesa durante la caída y el choque. Un desvío pequeño indica que la silueta se mantuvo próxima a la original.

| Filtro | Menos variación en PNG | En MP4 | En GIF | Desvío en PNG |
|---|---:|---:|---:|---:|
| Qwen4 35B A3B · Adaption | 16.7 % | 13.9 % | 18.2 % | 0.07 px |
| DeepSeek V4.1 Flash · Adaption | 1.1 % | 1.4 % | 0.7 % | 0.03 px |
| GLM 5.3 · SPUR | 45.8 % | 53.4 % | 38.2 % | 6.11 px |
| **ISyVG estabilizado** (referencia) | 84.6 % | 84.0 % | 85.4 % | 0.46 px |

La [estabilización de ISyVG](DISENO.md#el-pelo-que-se-mueve) se desarrolló antes de la prueba y se incluye como referencia. Compara cada píxel con los de cuadros vecinos y reduce la mezcla cuando cambia el contorno. También usa un tramado fijo para el GIF. En el MP4 de esta toma, la variación pasó de 5.25 a 0.84 niveles de color por canal. Los cuerpos y el pelo se simulan antes de procesar los píxeles.

## Cómo se compararon los filtros

1. Partimos de los mismos PNG generados con [ISyVG 8fff442](https://github.com/DannyBaanks/ISyVG/commit/8fff442c98eefe14ae86862ef96a63f7de9c57c6) y Blender 5.3.1 en CPU. La toma dura dos segundos a 24 fps, con 480 × 300 píxeles y 32 muestras. La prueba usa estos ajustes para controlar el coste. El comando normal del [README](../../README.md#simular-un-video) usa la calidad del generador.
2. Cada modelo recibió el mismo encargo en una carpeta vacía de ISyCode. En una sola acción debía escribir una función de Python para reducir el parpadeo con NumPy o SciPy, conservar el detalle y evitar estelas. La entrada y la salida eran secuencias RGB de 8 bits. Los modelos trabajaron por separado.
3. Ejecutamos las tres funciones sin modificarlas y codificamos los resultados con la misma versión de ISyVG que el original. Al repetir cada ejecución, los PNG, el MP4 y el GIF coincidieron byte por byte para cada filtro.
4. Medimos los archivos de cada propuesta antes de montar el video comparativo. Para el reposo tomamos los cuadros 36 a 47, numerados desde cero. En el rectángulo de la pelota, desde el píxel (186, 206) hasta el (248, 250) inclusive, promediamos la diferencia absoluta por canal RGB entre cada par de cuadros consecutivos. La reducción es `100 × (1 − variación filtrada / variación original)`.
5. Para comprobar el movimiento usamos los cuadros 00 a 11. En cada píxel asignamos un peso turquesa de `min(G − R, B − R) − 3`, limitado al intervalo de 0 a 65. Calculamos el centro ponderado y medimos su distancia en píxeles al centro del original en el mismo instante. Es una medida de la imagen y no representa un cambio en la trayectoria física.

Los resultados describen una toma de cámara fija. La variación incluye tanto ruido como movimiento residual de las hebras. Por eso el choque y el reposo se revisan juntos. El reto separado de modificar el generador quedó incompleto para los tres participantes. La tabla solo compara las funciones que entregaron por archivo.
