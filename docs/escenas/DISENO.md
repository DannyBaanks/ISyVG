# ISyVG fuera del SVG: escenas con materia y luz

Cómo está hecho el SDK de `isyvg/escenas` y por qué. El núcleo de ISyVG no cambió ni una línea.

## 1. Qué lo amarra al SVG

Son las dos cosas, y no pesan igual.

| Capa | Archivo | Qué tan hondo |
|---|---|---|
| Formato de salida | `isyvg/svg.py`, `isyvg/cli.py`, `SAVE` en `isyvg/core.py` | Poco. `svg.py` son 70 renglones y solo escribe lo que ya está decidido |
| Modelo de dibujo | `Path` y `State` en `isyvg/core.py` | Mucho. Todo es un trazo plano con **un** color, un grosor y `CAP`/`JOIN`, que son palabras de SVG |
| Modelo de escena | `isyvg/scene.py` | Mucho. `z` es orden de pintado, no distancia, y cada cuadro se traduce a texto de la pluma |

Cambiar `svg.py` por algo que escriba PNG daría el mismo dibujo plano en otro archivo. Un trazo no sabe de qué está hecho, de dónde le pega la luz ni qué tiene detrás.

Por eso el resplandor, la viñeta o el grano siempre había que sumarlos después, ya en pixeles y con otro programa.

## 2. La idea: la pluma deja de ser el papel

La pluma se queda como está, exacta y con su DENY. Arriba va un modelo nuevo donde las cosas tienen forma, material y lugar. **Un programa ISyVG pasa a ser un material más**: es la lámina dentro de un cuadro parado en la mesa.

```
escena (JSON) → resolver → plano → revisar → pintar → medir
                   │                  │         │        │
                   └──── cada fallo se anota solo ───────┘
```

La escena es un dato, no un programa. Por eso un fallo se guarda entero y se puede volver a correr tal cual, cosa que con una función de JavaScript o Python no se puede.

## 3. El vocabulario

Cerrado a propósito. `python3 -m isyvg.escenas palabras` lo imprime completo: dos escenas de ejemplo, los campos, las palabras y cómo se dibuja con la pluma. Es todo lo que un agente necesita leer, y una prueba revisa que los ejemplos y los trazos de la guía funcionen.

Lo que se pide y no está se anota en la escena, `"no_tengo": ["un paraguas"]`: se pinta lo demás y se dice qué faltó. Si falta todo, `"cosas": []` con `no_tengo` contesta `NADA_QUE_PINTAR`, que no es un error por corregir. Es para que un agente no entregue otra cosa en su lugar.

| El agente elige | Hay |
|---|---|
| `pieza` | taza, vaso, botella, cuenco, plato, libro, vela, naranja, cuadro, esfera, caja, cilindro, gato |
| `material` | cerámica, barro, vidrio, acero, cobre, oro, madera, mármol, plástico, goma, tela, cera, pelaje |
| `luz` | ventana, dorada, nublado, estudio, noche |
| `camara` | producto, tres_cuartos, a_ras, cenital, detalle |
| `lugar` | estudio, estudio_oscuro, mesa_madera, mesa_marmol |
| dónde va | `sobre`, `dentro` (de un cuenco), `junto_a`, `en_cm`, o nada y se acomoda sola |

```json
{"lugar": "mesa_madera", "luz": "ventana", "cosas": [
  {"pieza": "libro", "color": "azul", "giro": 18},
  {"pieza": "taza", "contenido": "cafe", "sobre": "libro"},
  {"pieza": "naranja", "junto_a": "libro"}]}
```

Lo que el agente **no** elige, porque ahí es donde se pierde el nivel:

- **Medidas reales.** Una taza mide de 6 a 13 cm y no se puede pedir de 40.
- **Orillas redondeadas.** Ninguna esquina es perfecta; una esquina perfecta no agarra luz y delata el truco.
- **Colores que existen.** El blanco y el negro puros se recortan a lo que refleja una superficie real.
- **Encuadre, enfoque y exposición.** Se calculan y se miden, no se adivinan.
- **Apoyo.** Nada flota ni se encima: si no cabe, se rechaza y dice qué cambiar.

## 4. Por dónde sale a pixeles

Por dos motores detrás del mismo contrato (plano y mallas entran, un PNG sale): **Cycles de Blender** (`cycles.py` y `cycles_dentro.py`, probado con Blender 5.3.1) y **Bob** (`bob.py`, un trazador de un solo archivo sin dependencias). El modo `auto` pinta con Bob las fotos rápidas y con Blender las normales y finas: Bob tarda y ocupa mucho menos, pero sus colores todavía no son los de Cycles. Si el binario de Bob no está (`ISYVG_BOB` o `bob` en PATH), no abre o falla pintando, la rápida la pinta Blender y un aviso `MOTOR` dice por qué, también en el registro de fallos. Forzar Bob sin binario es error accionable y no pinta nada. Ni el vocabulario ni el corpus se enteran del motor: `corpus --motor bob` pinta los casos que llegan a foto y compara los mismos avisos.

No escribí un motor propio porque lo que da nivel aquí son los materiales y la luz, y un trazador nuevo tardaría mucho en alcanzar a uno que ya existe. Bob no se vende con el repo ni se descarga en runtime: se instala desde sus releases verificando el SHA256. Sin ningún motor todavía funcionan `revisar` y el corpus sin pintar.

Calibraciones del adaptador Bob: su apertura es diámetro en metros, no f-stop; la exposición se mide con una foto chica como en Cycles; la luz dorada lleva receta propia porque su pared no tiene `visible_shadow`; y su conteo de píxeles visibles por pieza alimenta el aviso TAPADA. La malla que va a Bob es la fina, la misma que a Blender; la gruesa es solo para medir, porque en la foto se le ven las caras. Una prueba pinta una esfera con cada una y lo comprueba en los pixeles.

La misma escena da el mismo PNG, byte por byte, en la misma computadora y con el mismo motor. En otra, o con otra versión del motor, no está comprobado.

`revisar` mira la escena sin pintarla: qué tanto se ve de cada cosa, qué la tapa, si queda chica o fuera.

### Cuando la escena se mueve

Un video es la misma escena más lo que cae. `video.py` la resuelve como foto, `fisica.py` convierte cada cosa en un cuerpo con forma, peso, fricción y rebote, y Rapier (compilación determinista, 480 pasos por segundo) dice dónde está cada uno en cada cuadro. Es un motor aparte, como Bob y Blender: recibe formas y devuelve posiciones, sin saber qué es una taza.

- **Todo pesa.** También lo que nadie empuja. Si el libro se queda quieto es porque la física lo deja quieto.
- **Las formas son las que se pintan.** Esfera, caja y cilindro exactos; el vaso y la botella, su envolvente sobre un pie de cilindro, para que parados no se mezan; el cuenco, su pared de verdad en trozos convexos, para que algo pueda caer adentro. La naranja de la foto es un poco achatada y la que rueda es redonda, porque si no se hundiría en la mesa a cada vuelta. El plato y el cuadro recargado se rechazan en vez de fingirlos.
- **El rodado frena con su propia ley.** Rapier no trae resistencia a rodar; se aplica un par contrario al giro (μ·m·g·r), solo mientras la cosa está apoyada.
- **Con pelo pinta Blender.** Tarda mucho más que Bob: de 25 a 40 segundos por cuadro en `rapida` con cuatro núcleos.
- **Una cámara y una luz para todo el video.** El encuadre cuenta todo el recorrido, no solo dónde acaba, y la exposición se mide una vez. Los cuadros donde nada se movió se copian.
- **Bob mueve la pieza, no la malla.** Cada malla se guarda una vez y Bob la gira y la pone en su lugar, así la veta de la madera va con ella.
- **Avisa** si algo se salió de la mesa, si no alcanzó a quedarse quieto, si se volcó una vela o si algo quedó sobre la boca de una cosa hueca, que para la física es maciza.

El plan de usar Rapier como motor aparte es de Muse, que lanzó el mismo reto a tres modelos. La forma de meterlo en el SDK viene de la entrega de Qwen 4 y la física, de la de DeepSeek 4.1.

### El pelo es un sistema, no un dibujo

`pelo.py` no coloca ni posa pelos. Hay **un formato** (`Formato`): largo, grosor, peso, de qué es la fibra y cómo sale de la piel. `corto`, `medio` y `largo` son el mismo formato con otro largo. Lo demás sale de tres capas:

1. **Comportamiento.** Cada mechón es una varilla elástica clavada en la piel que se dobla por su propio peso. Todo cabe en un número, `16·ρ·g·peso·largo³ / (E·grosor²)`: abajo de 1 el pelo se sostiene y arriba de 10 cuelga. Por eso el doble de largo cae ocho veces más, sin que nadie lo escriba. Una prueba lo compara con la misma ecuación integrada por otro camino.
2. **Relación.** Los mechones se apoyan en la piel, en el pelo que tienen abajo y en la mesa. La dirección de crecimiento es un campo sobre la piel, con su remolino donde nace.
3. **Dibujo.** Las hebras se leen de los mechones ya resueltos. Cuántas son y qué tan gruesas depende de cuánto mide un pixel ahí, y no cambia nada de lo anterior.

La idea viene de ISyWorld: una tabla de materia (`FIBRAS`, como su `matter.js`) que dice qué valores tienen fuente en `seguro`, el peso sale de la densidad y el dibujo va aparte. Nada en el sistema sabe que la fibra es pelo de animal: una pluma o un pasto serían otra fila y otro formato, pero no están hechos ni probados.

Lo pinta Blender, también en `rapida`. Bob trae un pelo propio, pero ahí la caída se escribe a mano (`lift`, `lie`), no recibe hebras ya resueltas.

### El pelo que se mueve

En un video, `pelo_vivo.py` mueve las mismas varillas en el tiempo, 240 pasos por segundo. Nada de eso se anima a mano; al formato no se le agrega nada, solo entran tres cosas que en una foto no hacen falta:

- **Inercia.** El mechón sigue por donde iba hasta que su rigidez lo regresa. El vaivén de uno de 5 cm sale a menos de 5 % del que da la teoría de una varilla empotrada.
- **Aire.** Frena lo que sobresale y casi nada de lo que está adentro, porque el pelaje lleva su aire consigo. En una caída levanta el pelo largo, y el mojado menos.
- **Roce.** El pelo contra el pelo gasta el movimiento. Es un número estimado (`ROCE`).

**Quién aplasta a quién.** Para Rapier, una cosa peluda pesa lo que su silueta, pero lo duro es la piel de abajo. Entre la piel y lo que toca empuja el pelo, con la ley de van Wyk para una masa de fibras: la presión sale de cuánto del hueco es fibra. Por eso una bola peluda rebota poco, una naranja se hunde en un cojín y nadie escribe cuánto. En la foto ese hundimiento no se calcula, y poner algo quieto sobre pelo se sigue rechazando; en un video se deja caer encima. Donde hay pelo la física da 3840 pasos por segundo, porque a 2 m/s un pelaje se cruza en uno de los normales.

Los mechones no chocan entre sí, solo con la piel, la mesa y las demás cosas. Por eso se reparten entre procesadores y sale lo mismo. El pelo sigue al cuerpo y no lo jala.

Las hebras se escogen una vez y cada cuadro mueve las mismas. Un solo Blender se queda abierto y recibe lo que cambió desde el último cuadro que pintó. Así se acumulan incluso los desplazamientos pequeños.

Con la cámara fija, el muestreo de Cycles puede hacer que el pelo centellee aunque apenas se mueva. Antes de guardar los PNG, ISyVG compara cada píxel con los de hasta cuatro cuadros anteriores y cuatro posteriores en la misma posición. Si cambia mucho el color del píxel o de su entorno, corta la mezcla en ese punto para conservar el contorno en movimiento. Los cuadros repetidos se copian tal cual. El GIF usa un tramado Bayer fijo para que los cambios de color de un objeto no se propaguen al fondo. La posición de los cuerpos y las hebras se calcula antes de estos pasos.

Falta: viento, y que el pelo se aplaste en las fotos.

### Un animal son huesos con carne, en zonas

`animal.py` no tiene un gato esculpido. Tiene una lista de `Hueso`: dos puntos, un radio en cada uno y la zona a la que pertenece. La piel es la unión suave de todos. Otra pose mueve puntos; otro animal cambia la lista.

- **Las zonas** (cráneo, mejilla, pecho, lomo, pata, cola…) dicen cuántas veces el largo del formato mide ahí el pelo, qué tan acostado va y qué tan claro es. El formato sigue siendo uno: `"pelo": "largo"` alarga todo el gato y conserva las proporciones.
- **La dirección** sale de los mismos huesos: en la cara se aleja de la nariz y en el cuerpo va hacia abajo o hacia cada punta. En medio se mezcla, así que es continua, y una prueba revisa que en el lomo nunca se anule: ahí nacería un remolino.
- **Las rayas** son una función del lugar en el cuerpo. El color que se pide es el del pelo; el de las rayas y el claro salen de él.
- **Los bigotes** son la misma varilla que cualquier pelo, solo más gruesa.
- Con `camara: detalle` y `foco` en un animal, el encuadre es su cara.

La pose sentada, la altura y la mezcla de naranja con crema vienen de los gatos de ISyWorld (`salas/gatos.js`, `vida/cuerpo.js`). Solo hay esa pose.

### Un animal que se mueve

En un video, `animal_vivo.py` le da al gato motivos para moverse, no una animación. Tiene tres capas:

1. **Articulaciones.** Cada una es un punto y cuánto gira con ella cada lugar de la piel: cuello, cabeza, orejas y siete en la cola. La piel, las raíces del pelo, los bigotes y los ojos leen lo mismo. Un lugar a media articulación gira la mitad, así el cuello se tuerce sin adelgazarse.
2. **Músculos.** Un resorte amortiguado lleva cada articulación a donde debe estar. Por eso arranca, llega y se detiene, y nada brinca.
3. **Atención.** Lo que se mueve llama la vista y lo que choca hace ruido. Los ojos van primero, la cabeza los sigue y los devuelve a su centro, las orejas voltean al ruido y la cola barre más ancho y más rápido con el interés. Todo sale de lo que la física dice que pasó. Si no pasa nada, respira, parpadea y mira alrededor.

El pelo es el de `pelo_vivo.py`, con una postura por mechón en lugar de una para todo el cuerpo. Donde el cuerpo se mueve tan suave que el pelo no lo notaría, como en una respiración, el mechón solo acompaña. La cola lleva su propia piel, porque en reposo toca las patas y tiene que separarse de ellas.

El tamaño del cuadro decide el grosor de las hebras: mientras más pixeles, más delgadas y más. Hay un tope por abrigo (`CUADRO`, en `cycles.py`) para que el tiempo no se dispare. Un cuadro de video lleva menos muestras que una foto, porque además se limpia con sus vecinos.

Para la física el gato es un cuerpo fijo con su forma: las cosas chocan con él y él no se mueve de su lugar. La cola choca como si estuviera quieta. Las velocidades y los ángulos se ajustaron a ojo, no se midieron en un gato.

Falta: que camine, que cambie de pose y que toque las cosas.

### El aire es uno solo

`aire.py` resuelve el aire de toda la escena y `nubes.py` le dice dónde está el calor y qué estorba. Vapor, humo y niebla son el mismo formato, `Humo`, con otros números: qué tan caliente sale, cuánta luz tapa un gramo y si es agua.

1. **El movimiento** vive en una malla de 3 a 7 mm. El calor empuja hacia arriba y el frío hacia abajo, el aire no se amontona, tiene la viscosidad del aire y no entra en las cosas. Cada fuente da vatios: una taza servida unos 3, una mecha recién apagada 1.6, una flama 32. La velocidad de la columna sale de ahí.
2. **Lo que se ve** vive en trazadores, cientos de miles por segundo, que el aire arrastra. El humo casi no se difunde solo, y por eso sus láminas quedan delgadas mientras el aire las dobla.
3. **El vapor** no trae un tiempo de vida. Se compara el agua que hay en cada mezcla con la que ese aire puede guardar: donde sobra hay gotas, y donde falta desaparecen.

En un video, lo que se mueve empuja el aire con su velocidad. La niebla baja está encerrada en una caja más grande que el encuadre, y se desvanece antes de llegar a la orilla. Blender recibe la nube como una lista de números y arma el volumen con sus propios nodos, sin instalar nada más.

La luz también cambia: atravesar una nube cuesta mucho más, así que un cuadro lleva menos muestras (`CON_NUBES`). Los cuadros vecinos no se mezclan, porque en la niebla que avanza dejarían fantasmas.

Lo que no hace: el calor que cruza la columna sale hasta 25 % arriba del que se dio, porque la malla es gruesa. La niebla ligera y la densa son parejas y no se mueven. La vela encendida no se apaga a medio video, el vapor no moja y la cola y la cabeza del gato no empujan el aire. La opacidad y los vatios son estimaciones, no medidas.

### Un líquido que se mueve

`agua.py` decide qué líquido se mueve y qué tan fino, y `motor/agua.mjs` lo resuelve en el mismo proceso que Rapier. Primero se simula la escena con los líquidos quietos. Si nada tocó el recipiente ni lo movió, ahí acaba: el agua se pinta como en una foto. Si algo lo tocó, se simula otra vez con el líquido suelto y el recipiente con su pared de verdad.

1. **El movimiento.** El líquido son partículas, y en cada paso una malla armada alrededor de ellas busca la presión con la que ni se amontonan ni cruzan lo sólido (APIC, con la parte sólida de cada cara). Un cuerpo en el agua entra en esa misma cuenta, así que flota, se hunde o se deja llevar por su peso y nadie lo escribe. Cada líquido trae densidad, tensión superficial y viscosidad.
2. **El charco.** Sobre una mesa el agua queda a unos 3 mm, menos de lo que mide una celda. Ahí se ve desde arriba: qué tan honda está en cada lugar (`motor/charco.mjs`). La orilla avanza con un ángulo y regresa con otro mucho menor, y entre los dos se queda donde está. Por eso el charco conserva su forma en vez de encogerse.
3. **Las gotas sueltas** que vuelan lejos salen de la malla y siguen solas. Chocan con todo igual que las demás.
4. **La superficie** se arma aparte (`motor/piel.mjs`), a partir de dónde quedó el líquido en cada cuadro. Lo que se aparta de lo liso menos de lo que la malla distingue se quita, porque en un espejo hasta una décima de milímetro se nota. El dibujo no cambia nada de lo que pasó.

El movimiento usa solo sumas, restas, multiplicaciones, divisiones y raíces. La misma escena da la misma agua, y una prueba lo revisa repitiendo una toma en la misma computadora.

Casi todo lo que se ve del agua es lo que refleja. Con luz de `ventana` y un líquido suelto se agrega otra ventana más tenue al fondo, donde la cámara la encuentra en el charco. Los cuadros vecinos no se mezclan, porque dejarían fantasmas.

Los videos llevan 100 mil partículas en `rapida`, 300 mil en `normal` y 600 mil en `fina`. En `fina`, simular el vaso toma unos 8 segundos por cuadro y la naranja unos 11. Pintarlo en 1600 × 1000 toma alrededor de 20 en una RTX 4060. ISyVG pinta con el procesador; esa medida se tomó cambiando a mano el dispositivo de Cycles.

Algo que pesa más que el líquido y es muy grande para su cuenco lo saca y queda a la vista. El aviso `QUEDA_ASOMADA` lo dice, con el tamaño que sí quedaría cubierto.

Lo que no hace: dos líquidos en un mismo video, mojar el pelaje, soltar vapor cuando se mueve, empapar la madera ni formar burbujas. La tensión y la viscosidad del agua son las de las tablas. Las del café, el té y la leche, los ángulos de la orilla y lo que frena la madera son estimaciones.

### Una tela en el viento

Está en el ejemplo [`ventana`](../../examples/escenas/ventana/), fuera del vocabulario del JSON.

1. **La tela** son nudos unidos por hilos (XPBD con pasos muy cortos). Casi no se estira a lo largo de los hilos, cede en diagonal y se dobla con nada. Un hilo que pasa de 3 % le pasa lo que sobra al vecino. Dos partes que se acercan más de lo que mide el tejido se separan; con menos distancia, los nudos se cuelan entre nudos.
2. **El aire** es el mismo `Aire` del vapor, con un muro, un hueco y rachas del lado de la calle. Lo que cruza la tela pierde presión según qué tan rápido la cruza. Eso empuja la tela, y la misma cantidad se le quita al aire. La cuenta es implícita, así que la tela nunca regresa el viento de más.
3. **El gato** es sólido para el aire y para la tela. Mira la orilla de la cortina con la misma atención que en `gato_que_mira`, y a cada mechón le toca el aire que pasa a una celda de su piel.

La misma simulación en la misma computadora da la misma tela, bit por bit. Los límites están en el README del ejemplo.

## 5. El corpus que crece solo

Lo común es que un fallo se guarde cuando alguien lo confirma y lo explica. Aquí nadie reporta nada.

**Cómo se anota.** Toda corrida pasa por `Corrida`, en `fallos.py`. Escribe que empezó antes de trabajar y cómo terminó después.

| Qué pasó | Cómo se entera |
|---|---|
| La escena está mal | El rechazo se guarda antes de que el agente lo lea |
| Salió, pero mal | La revisión y la foto se miden: tapada, chica, fuera, quemada, oscura, confundida con el fondo, luz que no llegó |
| El SDK reventó | Se guarda el error, la fase y el lugar del código |
| Mataron el proceso | Quedó el inicio sin final; lo anota la **siguiente** corrida |

**Qué se guarda.** La escena tal como llegó, la fase, los códigos, las medidas, el tiempo y qué procesos la llamaron. Nunca lo que el agente opina. También se cuentan las corridas limpias, porque sin ellas no se sabe si 40 fallos son muchos.

**La cura también se anota sola.** Cuando la misma escena vuelve a correr y ese fallo ya no está, se guarda qué cambió entre las dos versiones. A la siguiente vez el mensaje trae lo que ya funcionó:

```
DENY MATERIAL_DESCONOCIDO cosas[0].material: El material «porcelana» no existe. Hay: …
Ya pasó 2 veces; antes se arregló con: material → ceramica
```

Solo cuenta como cura si la corrida pasó de esa fase y sigue siendo la misma escena. Una cosa que se quitó aparece como «quitarla», no como arreglo. Un título, un dibujo o el nombre de otra cosa nunca se ofrecen como cura, porque solo sirven en la escena donde se escribieron; lo crudo sí los guarda.

**Cómo crece el vocabulario.** Las palabras que piden y no existen se cuentan. Si «cuchara» sale veinte veces, esa es la siguiente pieza. No la decide nadie a ojo.

**Dónde vive.**

- Lo crudo, en `~/.local/share/isyvg/fallos/`: un renglón por corrida, solo se agrega. Privado, no sale de tu PC, y el índice se rehace desde ahí.
- Los casos locales no se copian a ningún lado: se leen de lo crudo, uno por tipo de fallo.
- Los del repo están en `isyvg/escenas/corpus/`. Pasar uno local al repo es a mano (`corpus --publicar`), porque el repositorio es público.

Unos casos pasaron de verdad y otros se escribieron para cubrir cada tipo de fallo; cada archivo lo dice en `ocurrio`.

## 6. El segundo uso: dibujar lo que se cree ver

No está construido. El diseño lo deja listo en un punto: `revisar` devuelve una fila por cosa con su caja, cuánto se ve y a qué distancia está. Eso es estructura, y se puede comparar con lo que FlowSight saca de una captura (`flowsight_relations.py` ya da cajas y relaciones).

Contra una captura de pantalla haría falta otro `lugar`, «pantalla», con piezas de interfaz (panel, botón, texto) y salida plana por la misma pluma, sin luz ni cámara. Contra una foto no serviría comparar pixeles: la luz y la textura cambian aunque la escena sea la misma.

## 7. Límites

- El registro no sabe si algo se ve **feo** o no parece lo que es. La luz dorada salió azul en mi primera prueba y ningún aviso saltó; lo vi a ojo y de ahí nació `LUZ_NO_LLEGA`. Ese hueco siempre va a existir.
- Doce piezas son de bodegón y la otra es un gato. No hay gente, plantas, tela suelta, cuartos ni exteriores.
- La luz que el vidrio concentra sobre la mesa no se calcula; su sombra es una aproximación.
- Un proceso que muere se anota hasta la corrida siguiente, no en el instante.
- Si una escena no tiene nombre y no viene de un archivo, sus fallos se guardan pero no se ligan con su cura.
- Lo probaron tres modelos con solo la guía, dos veces, con los mismos seis pedidos. Con la primera guía llegaron a foto 16 de 18; con la segunda, 18 de 18. Es una corrida por pedido, y la guía se corrigió viendo esos mismos pedidos: con pedidos nuevos no está medido.
- El ejemplo de la guía se cuela en lo que otros hacen. Con uno solo salieron cinco cuadros que nadie pidió, y dos de tres botellas de producto con cosas de más. Ahora hay dos ejemplos y dice que se ponga solo lo pedido: las tres botellas salieron solas. Solo se repitió la botella; los otros cinco pedidos no se han vuelto a probar. El registro no nota las cosas de más, porque no sabe qué se pidió.

La lista de casos está en [CORPUS.md](CORPUS.md).

## 8. Cómo correrlo

```bash
python3 -m isyvg.escenas foto examples/escenas/cuadro.json -o cuadro.png
python3 -m isyvg.escenas fallos
python3 -m isyvg.escenas corpus --locales
```
