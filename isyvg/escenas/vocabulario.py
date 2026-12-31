"""The closed vocabulary. An agent combines these words; the craft lives here.

Nothing outside these tables reaches the renderer. A word that is not here is
rejected with the closest one that is, and the rejection is recorded: the words
agents ask for and do not find are what should be added next.
"""

from __future__ import annotations

# Albedos stay inside what real surfaces reflect (see escena.albedo): pure
# white and pure black are the first thing that makes a picture look fake.
COLORES = {
    "blanco": "#ece8df", "crema": "#e6d8bd", "arena": "#cdb48e", "gris": "#8d8f91",
    "carbon": "#2e3033", "negro": "#191a1c", "terracota": "#b5593a", "rojo": "#a5231f",
    "naranja": "#d9731f", "mostaza": "#cf9a2b", "verde": "#4f7148", "salvia": "#93a48a",
    "turquesa": "#2f8586", "azul": "#2b5c8f", "marino": "#1e2f4a", "rosa": "#d69a94",
    "morado": "#5f4374", "cafe": "#5a3a26",
}

# receta: which shader builds it. `teñible`: whether it takes a color.
MATERIALES = {
    "ceramica": {"receta": "esmalte", "color": "blanco", "rugoso": 0.14},
    "barro": {"receta": "mate", "color": "terracota", "rugoso": 0.82},
    "vidrio": {"receta": "vidrio", "color": None, "rugoso": 0.0},
    "acero": {"receta": "metal", "color": None, "tono": "#cbcac8", "rugoso": 0.24},
    "cobre": {"receta": "metal", "color": None, "tono": "#f6c4aa", "rugoso": 0.2},
    "oro": {"receta": "metal", "color": None, "tono": "#ffdc93", "rugoso": 0.16},
    "madera": {"receta": "madera", "color": None, "tono": "#9a6a40", "rugoso": 0.46},
    "marmol": {"receta": "marmol", "color": None, "tono": "#dcd9d3", "rugoso": 0.12},
    "plastico": {"receta": "esmalte", "color": "rojo", "rugoso": 0.34},
    "goma": {"receta": "mate", "color": "carbon", "rugoso": 0.62},
    "tela": {"receta": "tela", "color": "azul", "rugoso": 0.9},
    "cera": {"receta": "cera", "color": "crema", "rugoso": 0.42},
    "pelaje": {"receta": "pelo", "color": "arena", "rugoso": 0.3},
}

# One format of hair per thing; these words only change its values. How it
# falls is never asked for: pelo.py works it out from length and weight.
PELOS = {"corto": 0.9, "medio": 2.2, "largo": 5.0}     # cm
PELO_CM, PELO_PESO = (0.4, 8), (0.3, 6)
CAMPOS_PELO = ("tipo", "largo_cm", "peso")

_DURO = ("ceramica", "barro", "acero", "cobre", "oro", "madera", "marmol", "plastico")
_TODO = (*_DURO, "vidrio", "goma", "cera")

# alto: usual height in cm, then the range that still looks like the thing.
# apoyo: something can stand on top of it.
PIEZAS = {
    "taza": {"alto": (9, 6, 13), "material": "ceramica", "va": ("ceramica", "barro", "acero", "cobre", "plastico"), "llena": True},
    "vaso": {"alto": (12, 7, 18), "material": "vidrio", "va": ("vidrio", "acero", "cobre", "plastico", "ceramica"), "llena": True},
    "botella": {"alto": (28, 16, 36), "material": "vidrio", "va": ("vidrio", "ceramica", "acero", "plastico"), "llena": True},
    "cuenco": {"alto": (7, 4, 13), "material": "ceramica", "va": _DURO, "llena": True},
    "plato": {"alto": (2.4, 1.6, 4), "material": "ceramica", "va": _DURO, "apoyo": True},
    "libro": {"alto": (3, 1, 7), "material": "tela", "va": ("tela",), "apoyo": True},
    "vela": {"alto": (9, 4, 22), "material": "cera", "va": ("cera",)},
    "naranja": {"alto": (7.4, 5, 10), "material": None, "va": ()},
    "cuadro": {"alto": (24, 12, 50), "material": "madera", "va": ("madera", "acero", "oro", "plastico"), "dibujo": True},
    "esfera": {"alto": (8, 2, 30), "material": "ceramica", "va": (*_TODO, "pelaje")},
    "caja": {"alto": (8, 1, 40), "material": "madera", "va": (*_TODO, "pelaje"), "apoyo": True},
    "cilindro": {"alto": (10, 1, 40), "material": "marmol", "va": (*_TODO, "pelaje"), "apoyo": True},
    "gato": {"alto": (36, 16, 45), "material": "pelaje", "va": ("pelaje",), "pelos": {"corto": 1.8, "medio": 3.0, "largo": 5.0}},
}

CONTENIDOS = ("agua", "cafe", "te", "leche")

# What floats. Only the cause is asked for: how it rises, curls and fades is
# worked out by aire.py from how hot the thing is.
HUMEAN = ("taza", "vaso", "cuenco")
SUBE = {"caliente": 0.12, "apagada": 0.17}      # m of room over the thing in the picture
NIEBLAS = {
    "ligera": "bruma en todo el lugar: se nota en las luces",
    "densa": "niebla en todo el lugar: lo lejano se pierde",
    "baja": "fría y pesada: corre sobre la mesa y rodea las cosas",
}

LUGARES = {
    "estudio": "fondo continuo claro, sin orilla",
    "estudio_oscuro": "fondo continuo oscuro",
    "mesa_madera": "mesa de madera y pared al fondo",
    "mesa_marmol": "mesa de mármol y pared clara",
}

# A dark backdrop has to come out dark, not be lifted by the light meter.
EXPO_LUGAR = {"estudio_oscuro": 0.42}

# expo: the mean brightness each light aims for; exposure is set by measuring.
LUCES = {
    "ventana": {"expo": 0.21, "dice": "ventana grande de un lado, sombra suave"},
    "dorada": {"expo": 0.20, "calida": True, "dice": "sol bajo y cálido, sombra larga"},
    "nublado": {"expo": 0.25, "dice": "cielo cubierto, casi sin sombra"},
    "estudio": {"expo": 0.27, "dice": "caja de luz, contraluz y relleno"},
    "noche": {"expo": 0.07, "calida": True, "dice": "una lámpara cálida y lo demás en penumbra"},
}

# elevation and turn in degrees, lens in mm, share of the frame things may fill.
CAMARAS = {
    "producto": {"alza": 16, "giro": 0, "lente": 85, "llena": 0.70, "dice": "de frente, un poco arriba"},
    "tres_cuartos": {"alza": 30, "giro": 24, "lente": 65, "llena": 0.72, "dice": "en diagonal"},
    "a_ras": {"alza": 5, "giro": 8, "lente": 70, "llena": 0.70, "dice": "al nivel de la mesa"},
    "cenital": {"alza": 88, "giro": 0, "lente": 60, "llena": 0.78, "dice": "desde arriba"},
    "detalle": {"alza": 20, "giro": 14, "lente": 100, "llena": 0.88, "dice": "cerca del foco"},
}

LADOS = {"izquierda": (-1, 0), "derecha": (1, 0), "delante": (0, -1), "detras": (0, 1),
         "delante_izquierda": (-0.7071, -0.7071), "delante_derecha": (0.7071, -0.7071),
         "detras_izquierda": (-0.7071, 0.7071), "detras_derecha": (0.7071, 0.7071)}
IGUALES = {"cubo": "caja"}         # another name for the same piece
RUEDAN = ("naranja", "esfera")   # what can lie inside a bowl

# What other models write when they mean one of ours (seen in the exam of Dec 24).
QUISO = {"tipo": "pieza", "nombre": "id", "alto": "alto_cm", "altura": "alto_cm", "tamano": "alto_cm", "tamaño": "alto_cm",
         "dentro_de": "dentro", "en": "en_cm", "posicion": "en_cm", "rotacion": "giro", "separacion": "separacion_cm", "encima_de": "sobre",
         "objetos": "cosas", "piezas": "cosas", "donde": "sobre, junto_a, dentro o en_cm (cada uno es un campo)"}

MAX_COSAS = 24
CAMPOS_ESCENA = ("escena", "lugar", "luz", "camara", "foco", "niebla", "no_tengo", "cosas")
CAMPOS_COSA = ("id", "pieza", "material", "color", "pelo", "alto_cm", "contenido", "caliente", "apagada", "dibujo", "giro",
               "sobre", "dentro", "junto_a", "lado", "separacion_cm", "en_cm")
