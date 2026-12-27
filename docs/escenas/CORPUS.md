# Casos del corpus

Cada uno es una escena completa en `isyvg/escenas/corpus/` que se vuelve a correr con `python3 -m isyvg.escenas corpus`. Los fallos nuevos se agregan solos al estante local.

## Pasaron de verdad

| Caso | Por qué está | Debe dar |
|---|---|---|
| circulo-que-no-hay | GLM pidió CIRCLE y TEXT. La pluma no los tiene: ahora el mensaje dice cómo se arman y la huella guarda la palabra. | `DIBUJO:UNKNOWN_OP:CIRCLE` |
| cuadro-en-blanco | GLM entregó el cuadro vacío, dijo que tenía un dibujo y salió sin avisos. | `DISPERSA:tres_cuartos`, `SIN_DIBUJO:cuadro` |
| desayuno-regado | DeepSeek separó todo de 16 a 24 cm: salió sin avisos y con las cosas diminutas. | `DISPERSA:cenital` |
| dibujo-que-no-se-ve | Qwen dibujó con el grueso de fábrica, 1 en un papel de 300, y en la foto no se veía nada. | `DISPERSA:tres_cuartos`, `TRAZO_FINO:cuadro` |
| libro-bajo-libro | Un libro casi tapado por el que lleva encima no es un error: el aviso salía de más. | nada, sale limpia |
| linea-de-cuatro-numeros | GLM escribió LINE con sus dos puntas. Fue lo que más se repitió en el primer examen. | `DIBUJO:BAD_ARITY:LINE` |
| lugar-por-su-descripcion | Qwen y DeepSeek escribieron la descripción del lugar en vez de su nombre. Se entiende, así que ya no se rechaza. | nada, sale limpia |
| luz-dorada-sin-sol | La pared tapaba el sol y la foto salía azul. Nadie avisó: se vio a ojo, y de ahí nació el aviso LUZ_NO_LLEGA. | nada, sale limpia |
| marmol-en-estudio | El mármol y el fondo claro tienen casi el mismo color y se pierde la orilla. | `CONFUNDIDA:cilindro:fondo` |
| naranja-sobre-cuenco | Los tres modelos quisieron poner fruta en un cuenco con «sobre». De ahí nació «dentro». | `NO_APOYA:cuenco` |
| referencia-a-cosa-rota | El SDK reventaba con KeyError cuando una cosa apuntaba a otra que ya venía mal. Lo anotó el registro solo, en su primera corrida. | `MATERIAL_DESCONOCIDO:porcelana` |

## Escritos para cubrir cada tipo de fallo

| Caso | Por qué está | Debe dar |
|---|---|---|
| campo-inventado | Un campo que no existe no se ignora en silencio. | `CAMPO_DESCONOCIDO:cosa:tamaño`, `CAMPO_DESCONOCIDO:escena:fondo` |
| cosita-lejos | Una pieza mínima junto a una grande se pierde en el cuadro. | `CHICA:esfera`, `DISPERSA:producto` |
| dibujo-roto | El dibujo del cuadro pasa por el mismo intérprete de siempre y trae su mismo DENY. | `DIBUJO:OUT_OF_CANVAS` |
| dos-en-el-mismo-lugar | Dos cosas no comparten espacio. | `ENCIMADAS:vela:taza` |
| dos-lugares-a-la-vez | sobre y en_cm se contradicen. | `DOS_LUGARES` |
| encima-de-esfera | Nada se sostiene sobre una esfera. | `NO_APOYA:esfera` |
| material-que-no-va | Una naranja de oro y un libro de vidrio. | `MATERIAL_NO_VA:libro:vidrio`, `MATERIAL_NO_VA:naranja:oro` |
| mesa-completa | Control: esta sale limpia. Si un aviso empieza a saltar aquí, el aviso es el roto. | nada, sale limpia |
| orden-al-reves | Se apoya en algo que viene después en la lista. | `REFERENCIA:orden` |
| palabras-que-no-existen | Pedir lo que no hay: se dicen todos los problemas de una vez. | `CAMARA_DESCONOCIDA:dron`, `COLOR_DESCONOCIDO:beige`, `CONTENIDO_DESCONOCIDO:jugo`, `LUGAR_DESCONOCIDO:jardin`, `LUZ_DESCONOCIDA:ventanal`, `MATERIAL_DESCONOCIDO:porcelana`, `PIEZA_DESCONOCIDA:cuchara` |
| pelo-que-se-pide-mal | Se pide cómo cae el pelo en vez de su peso, pelo en una taza y un pelo más largo que la bola. | `CAMPO_DESCONOCIDO:pelo:caida`, `PELO_VALOR:mas_que_la_cosa`, `SIN_PELAJE:taza` |
| pintar-vidrio | Vidrio, metales, madera y mármol traen su color. | `NO_SE_PINTA:oro`, `NO_SE_PINTA:vidrio` |
| plato-sobre-cilindro-chico | Lo ancho no cabe sobre lo angosto. | `NO_CABE_ENCIMA:cuenco:cilindro` |
| sin-cosas | Escena vacía. | `SIN_COSAS` |
| taza-gigante | El tamaño fuera de lo real es lo que más delata una escena. | `TAMANO:taza` |
| vela-detras-de-cuadro | Se pide y no se ve. | `TAPADA:vela:producto` |
