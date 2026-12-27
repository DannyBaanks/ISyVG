"""One second, articulated in the original shot's camera coordinate system."""

from math import cos, sin
from unittest.mock import patch

from control import cast, pen
from movie import ease, pulse
from pen import ICE, INK, WHITE, at, box, line, oval, path

from control import FRAMES, movie
from nib import Sheet, ink, scratch, tuft, variation

BLACK = "09091b"
BLUE = "28304d"
SLATE = "414f70"
BONE = "ffd6a1"
ORANGE = "ff862e"
TIP = (137, -42)
EDGE = (-50, 0)


def nail(s, i):
    # First Bézier knot is the crown on which the steel actually bears.
    d = [
        *EDGE,
        "C",
        -38,
        -7,
        -19,
        -13,
        2,
        -10,
        "Q",
        13,
        0,
        2,
        11,
        "C",
        -31,
        7,
        -51,
        13,
        -77,
        29,
        "Q",
        -70,
        11,
        *EDGE,
    ]
    if i == 1:
        s.tag("contact-nail", EDGE, path, BONE, d, BLACK, 3.1)
    else:
        path(BONE, d, BLACK, 3.1)
    path("b56850", "-75 27 Q-36 1 0 2 3 10 Q-31 5 -75 27")
    path("733045", "-22 -8 0 -10 4 10 -12 9 -4 5 -18 4 -10 0")
    path("fff2cf", "-74 26 Q-53 -5 -10 -8 -29 -1 -17 -2 Q-49 3 -74 26")
    ink(
        "753c38", [(-74, 27), (-53, 14), (-35, 9), (-16, 7), (-1, 10)], (0.1, 1, 2, 0.1)
    )
    if s.level >= 2:
        keratin(s, i)


def pad(s, i, lag):
    path(
        BLUE,
        "-6 -13 C-2 -23 16 -25 38 -15 Q60 -8 56 6 Q39 25 14 20 -4 16 -11 7 -7 3 -12 -4",
        BLACK,
        2.6,
    )
    path("15162d", "-8 9 4 1 17 4 9 9 36 6 24 12 50 8 Q25 28 1 16")
    path(SLATE, "-7 -10 Q9 -29 40 -12 18 -12 26 -9 9 -5 17 -11")
    oval(BLACK, 1, 0, 11, 15)
    nail(s, i)
    path("30182b", "-14 8 Q-9 -21 -2 -21 17 -16 6 -12 15 -7 3 -6 1 10 -6 13 -6 4")
    path("874441", "-15 -9 -9 -17 4 -14 -7 -13 3 -11 -7 -8 -14 1")
    path("15172f", "-14 -11 -5 -17 6 -15 20 -10 7 -11 13 -6 4 -8 0 -1 -9 6 -5 -4")
    ink(BLACK, [(-14, -9), (-17, -4), (-16, 4), (-8, 12), (2, 14)], (0.2, 2, 4, 0.4))
    if s.level >= 2:
        knuckle(s, i, lag)
    if i == 1 and s.level == 3:
        # The tooth and the reflected light fall across the crown and the fur behind it.
        path(
            pen.alpha("190e28", 0.57 * s.pressure),
            "-51 0 Q-33 -10 -12 -11 7 -13 18 -7 2 -8 4 -5 -14 -6 -32 -2 -45 4",
        )
        path(pen.alpha("ff9f36", 0.84 * s.pressure), "-51 0 -34 -5 -47 1 -33 5 -54 2")


def hand(s, f, anchor, load, lag):
    path(
        BLUE,
        "-66 -28 Q-35 -78 65 -65 L112 -68 96 -62 260 -83 270 57 117 55 126 64 61 54 Q-34 89 -59 36 -72 7",
        BLACK,
        5,
    )
    path(
        "17182f",
        "-28 18 47 32 32 21 114 33 82 19 232 -15 222 52 94 51 111 58 62 51 Q-8 89 -28 18",
    )
    path(
        SLATE,
        "-21 -42 Q7 -74 73 -62 54 -56 124 -63 106 -55 227 -78 171 -54 198 -53 89 -31 104 -42 44 -29 69 -48",
    )
    ink(BLACK, [(7, 38), (52, 44), (80, 39), (128, 43), (184, 36)], (0.2, 3, 1, 2, 0.1))
    if s.level >= 2:
        forearm(s, lag, load)
        palm(lag)
    # Project each digit separately. Index 1 is constrained through the load interval.
    for i, (x, y, angle, z) in enumerate(
        [
            (-23, -48, 17, 0.83),
            (-51, -14, 0, 1),
            (-48, 19, -9, 0.99),
            (-12, 54, -30, 0.83),
        ]
    ):
        width = z * (1 - load * (0.11 + 0.03 * i))
        if i == 1:
            k = ease(244, 248, f) * (1 - ease(254, 260, f))
            x += (anchor[0] - width * EDGE[0] - x) * k
            y += (anchor[1] - y) * k
        else:
            angle += load * (i - 1) * -5
            if i == 0:
                lift = pulse(f, 243, 247, 255)
                y -= lift * 19
                x += lift * 6
            x += 8 * load
            y += (i - 1) * 4 * load
        with at(x, y, width, angle, z * (1 + 0.12 * load)):
            pad(s, i, lag)


def rail(s, side, gap, load):
    with at(0, 0, 1, 0, side), at(0, 0, 1, gap):
        for i in range(8):
            x = 21 + 15 * i
            y = 17 - ((i - 3) * 0.9) ** 2
            tip = (x + 5, y - 19 - 4 * (i % 3 == 0))
            if i == 7 and side == -1:
                tip = TIP
                d = [*tip, 115, 9, 128, 18, 143, 8, 143, -9]
                s.tag("contact-tooth", tip, path, "88b1c4", d, BLACK, 2)
                path("e4ffff", "137 -41 117 7 129 8 136 -29")
                path("344258", "137 -36 141 -9 141 7 131 6")
                ink(INK, [(137, -40), (131, -24), (127, -5), (122, 7)], (0.3, 0.8, 0.1))
            else:
                path("88b1c4", [*tip, x - 7, y + 6, x + 10, y + 6], BLACK, 2)
                path("faffdf", [*tip, x - 5, y + 3, x, y + 2])
                path("425572", [*tip, x + 4, y + 4, x + 9, y + 4])
        path("465676", "-13 12 Q61 26 144 1 144 16 Q109 43 37 47 -12 37", BLACK, 3)
        path("20304b", "-11 26 Q67 48 144 8 143 16 Q89 53 32 45")
        path("acdbda", "-12 13 Q72 25 143 2 142 7 Q78 30 0 19")
        path(ORANGE, "-6 25 47 34 108 28 71 41 27 43 -6 36", BLACK, 2)
        path("ffda68", "16 30 54 34 99 30 53 37")
        for x in (19, 30, 41):
            path(BLACK, [x, 30, x + 6, 32, x, 43, x - 5, 42])
        for x, y in ((119, 20), (71, 31)):
            oval(BLACK, x, y, 5)
            oval("758994", x, y - 1, 3)
            line(WHITE, 1, [x - 2, y, x + 2, y - 2])
        if s.level >= 2:
            brushed(s, "upper" if side == -1 else "lower", gap)


def mechanism(s):
    oval(BLACK, 0, 0, 31)
    for r, c in [
        (27, "445874"),
        (23, "131632"),
        (18, "e96926"),
        (14, "ffd765"),
        (12, "181834"),
        (7, "345670"),
        (4, ICE),
    ]:
        oval(c, 0, 0, r)
    for a in range(0, 360, 45):
        with at(0, 0, 1, a):
            path(BLACK, "18 -2 25 -2 27 2 18 3")
            line("b1cde2", 1, "21 -3 25 -3")


def draw(f, level=3, fx=True):
    if f not in FRAMES:
        raise ValueError(f)
    s = Sheet(level)
    t = f / 24
    v = ease(240, 248, f)
    j = max(0, 1 - (f - 248) / 19) if f >= 248 else 0
    recoil = ease(251, 269, f)
    load = ease(246, 250, f) * (1 - ease(253, 260, f))
    s.pressure = load
    lag = sin((f - 248) * 0.61) * pulse(f, 244, 250, 263)
    gap = 34 - 14 * ease(245, 249, f) + 4 * ease(254, 263, f)
    pen.start("1c2541")
    with at(31 * j * sin(f * 2), 21 * j * cos(f * 3)):
        with s.family("set"):
            movie.aisle(t, 640, 393, -13, 2)
            box("1f172e77", -50, -50, 1380, 820)
        with s.family("skull"), at(1298 - 247 * v, 160 + 19 * sin(t * 5), 1.83, 6):
            with patch.object(cast, "flare", lambda *a: None):
                cast.skull(t, 0.92)
            if level >= 2:
                bone()
        hinge = (
            128 + 190 * v - 157 * recoil,
            579 - 147 * v + 86 * recoil,
            2.42,
            -16 - 14 * recoil,
        )
        with s.family("lower"), at(*hinge):
            cast.limb((-240, 0), (0, 0), 26)
            oval(INK, 34, 0, 58, 39)
            oval("532234", 46, 0, 45, 28)
            if level >= 2:
                ratchet(s, gap)
            rail(s, 1, gap, load)
            with at(0, 0, 1, 0, -1), at(0, 0, 1, gap):
                target = pen.point(*TIP)
        with (
            s.family("paw"),
            at(
                1199 - 291 * v - 67 * recoil,
                300 + 48 * v + 71 * recoil,
                2.42,
                -9 - 11 * recoil,
            ),
        ):
            a, b, c, d, x, y = pen.matrix
            u, w = target[0] - x, target[1] - y
            hand(
                s,
                f,
                ((d * u - c * w) / (a * d - b * c), (a * w - b * u) / (a * d - b * c)),
                load,
                lag,
            )
        with s.family("upper"), at(*hinge):
            rail(s, -1, gap, load)
            mechanism(s)
            if level >= 2:
                ferrule()
        if fx:
            with s.family("effects"):
                x, y = target[0] - pen.matrix[4], target[1] - pen.matrix[5]
                movie.rush(t, (x, y), 87, WHITE, 189)
                if f in (248, 249):
                    movie.shock(f, x, y, f - 248)
                elif f >= 250:
                    sparks(f, x, y)
    if fx and f not in (248, 249):
        with s.family("effects"):
            movie.dust(t, 38)
    return pen.program(), s


def base_clean(f):
    def off(*a):
        pass

    with (
        patch.multiple(movie, rush=off, dust=off, shock=off),
        patch.object(cast, "flare", off),
    ):
        return movie.frame(f)


def keratin(s, i):
    rng = variation("nail/" + str(i))
    path("db8965", "-72 24 Q-46 2 -18 2 L-7 4 Q-40 4 -72 24")
    path("ffc48a", "-60 14 Q-39 3 -17 3 -19 5 Q-45 8 -60 14")
    for j in range(11):
        # Fine growth lines along the curl, split before the tip.
        a = rng.uniform(8, 36)
        x = -73 + a
        y = 24 - 0.84 * a + 0.006 * a * a
        dy = rng.uniform(-3.5, 5.5)
        c = rng.choice(("59232fcd", "fcc388", "fffce0", "984538ac"))
        tuft(
            x, y + dy, -x - rng.uniform(8, 16), -y + dy, -3, rng.uniform(0.15, 0.57), c
        )
    for j in range(8):
        x = -12 - j * 1.82
        line(
            "682530ae",
            0.46,
            [x, -8 + j * 0.44, "Q", x + 4, -3 + j * 0.34, x + 2, 1 + j * 0.11],
        )
    s.mark("keratin-" + str(i), tuft, -17, 4, -0.4, 1.05, "fffce8")
    if s.level == 3:
        ink("ffedb7", [(-73, 25), (-56, 14), (-38, 9), (-21, 8)], (0.15, 0.8, 0.3))
        path("fffef4", "-59 7 Q-49 -2 -31 -5 -42 -1 -46 0 -41 0")


def knuckle(s, i, lag):
    # Short fan turning over the joint. The far edge lags, never the follicle.
    rng = variation("digit/" + str(i))
    for row in range(4):
        for j in range(11):
            x = 4 + 3.63 * j + rng.uniform(-2, 2)
            y = -17 + row * 8 + ((x - 17) / 8) ** 2 * 0.65 + rng.uniform(-3, 3)
            dx = rng.uniform(8, 21)
            dy = (row - 1.6) * 2.3 + (x - 19) * 0.18 + lag * 4
            col = rng.choice(
                (
                    (SLATE, "607590", "3b4c6e", "27324d"),
                    (BLUE, "384569", "243451", "19233c"),
                    ("101226", "1c233d", "16192d", "39415d"),
                    (BLACK, "181a32", "1a1d32", "0c0d1e"),
                )[row]
            )
            if row == 0 and j % 4 == 0:
                tuft(x, y, -dx * 0.6, dy * 0.7, -2, 1.6, col)
            tuft(x, y, dx, dy, -2, rng.uniform(0.4, 3), col)
    for j in range(11):
        x = rng.uniform(-12, 2)
        y = rng.uniform(-15, -9)
        tuft(
            x,
            y,
            rng.uniform(5, 17),
            rng.uniform(-6, 2) + lag,
            -0.7,
            0.63,
            "9998a2" if j % 4 == 1 else "171c31",
        )
    for j in range(9):
        x = 4 + j * 2
        line("0a091acd", 0.52, [x, 6, "Q", x - 1, 12, x - 6, 14])
    if s.level == 3:
        ink(
            "f99755",
            [(-12, -11), (-8, -15), (2, -17), (14, -20), (30, -18)],
            (0.35, 1.86, 0.13),
        )
        for j in range(5):
            tuft(
                2 + j * 3,
                -16,
                12,
                lag * 3 - 3,
                -1,
                0.65,
                "ffe49b" if j % 2 else "97c8cc",
            )
    s.mark("fur-digit" + str(i), tuft, 16, -4 + lag * 5, -3, 1.56, "b1ced5")


def forearm(s, lag, load):
    rng = variation("ulna")
    # Sweep a broken silhouette along both sides and over the wrist.
    for sign in (-1, 1):
        for i in range(42):
            x = -14 + i * 4.42
            y = sign * (59 + 5 * sin(x * 0.044) + rng.uniform(-5, 4))
            if x > 103:
                y += (-0.23 if sign < 0 else -0.08) * (x - 103)
            dx = rng.uniform(9, 37)
            dy = sign * rng.uniform(2, 14) + lag * 6
            col = (
                rng.choice((SLATE, "384464", BLUE, "52637e"))
                if sign < 0
                else rng.choice((BLACK, "16162d", "1d203c"))
            )
            tuft(x, y, dx, dy, sign * 3, 4, BLACK)
            tuft(x, y - sign * 1.4, dx * 0.96, dy, sign * 3, 3.25, col)
            if i % 3 == 0:
                tuft(
                    x,
                    y,
                    dx * 1.22,
                    dy + sign * 3,
                    6 * sign,
                    0.48,
                    "abe5e4" if sign < 0 else "5c4661",
                )
    for row in range(7):
        for j in range(24):
            x = -34 + j * 8.1 + rng.uniform(-3.6, 3.6)
            y = -51 + row * 15 + rng.uniform(-6, 7) - 0.06 * x
            dx = rng.uniform(12, 46)
            dy = sin(0.052 * x + 0.31 * row) * 8 + lag * 6 + (row - 3) * 1.2 - load * 5
            # Steeper shadows between the wrist extensors.
            pool = (
                ("3f5176", "748ca6", "263550", "536285")
                if row < 2
                else (
                    ("29324e", "364160", "181e36", "262943")
                    if row < 4
                    else ("111529", "262641", "121528", "0f1021")
                )
            )
            c = rng.choice(pool)
            tuft(x, y, dx, dy, -4, rng.uniform(1, 6), c)
            for k in range(2):
                tuft(
                    x - 2,
                    y + rng.uniform(-3, 3),
                    dx * rng.uniform(0.7, 1.34),
                    dy + rng.uniform(-4, 5),
                    -4,
                    rng.uniform(0.25, 0.95),
                    rng.choice(pool),
                )
    # Curved crosshatching rolls away from the camera.
    for k in range(3):
        for j in range(19):
            x = 24 + 42 * k + j * 2.03
            y = 16 + 6 * sin(x * 0.05)
            line(
                "080c1cba",
                0.59,
                [x, y, "Q", x - 2, y + 10, x - 13, y + 20 + 3 * sin(j)],
            )
    if s.level == 3:
        for j in range(24):
            x = rng.uniform(-10, 142)
            tuft(
                x,
                -46 - 9 * sin(x * 0.066),
                rng.uniform(10, 33),
                -6 + lag * 4,
                -3,
                0.6,
                "a6d5e8",
            )
        for i in range(12):
            tuft(
                7 + i * 2.7, 37 - i * 2, 12 + sin(i) * 4, 8 + lag, -3, 0.51, "ac53378a"
            )


def brushed(s, side, gap):
    rng = variation("steel/" + side)
    # Cuts remain in metal space. Only the narrow specular band moves.
    path("1a2341", "-8 17 Q65 35 140 4 130 12 Q83 35 4 23")
    path("879faa", "26 44 78 42 136 19 118 30 74 45")
    for i in range(50):
        x = rng.uniform(20, 124)
        y = 22 + 0.10 * x - 0.0013 * x * x + rng.uniform(-3, 6)
        dx = rng.uniform(1, 11)
        tuft(
            x,
            y,
            dx,
            -dx * rng.uniform(0.14, 0.74),
            -0.12,
            rng.uniform(0.11, 0.55),
            rng.choice(("0c0d22", "e4efe2", "91b3c4", "192344")),
        )
    for j in range(16):
        x = 22 + 6 * j
        y = 17 - 0.00093 * (x - 33) ** 2
        line("162233", 0.5, [x, y - 1, x + 3, y - 3 - 0.7 * (j % 4)])
    for j in range(6):
        x = 19 + j * 14
        y = 12 - 0.00097 * (x - 40) ** 2
        for i in range(3):
            line("283444", 0.5, [x + i * 1.6, y, x + i * 1.6 + 2, y - 4])
    if s.level == 3:
        x = 28 + (gap - 20) * 4.4
        with at(x, 17 - (x - 26) ** 2 * 0.0011):
            path("ccfffcce", "-12 6 -1 0 11 -1 4 5")
            path("f8ffeb", "-4 5 6 -1 41 -4 8 2")
        ink(
            "eaffff",
            [(4, 13), (33, 16), (69, 15), (95, 12), (132, 4)],
            (0.2, 1.3, 0.1, 1.7, 0.1),
        )
        path("ffe39b", "141 6 144 0 142 15 132 21 139 14")
    for j in range(2):
        s.mark(f"wear-{side}-{j}", scratch, "f9ffe9")


def bone():
    for side in (-1, 1):
        with at(0, 0, side, 0, 1):
            ink(
                "614654", [(18, -17), (24, -32), (50, -51), (58, -64)], (0.2, 1.8, 0.35)
            )
            for i in range(14):
                x = 21 + 2 * i
                line(
                    "7c4c4aca",
                    0.65,
                    [x, -29 - i * 1.35, x + 1, -35 - i * 1.37 - 4 * sin(i)],
                )
            path("ff481a", "27 -11 49 -28 39 -10 35 -16")
            path("fffacf", "38 -11 40 -23 42 -14")
    line("562434", 1.3, "14 -86 21 -75 16 -63 22 -68 29 -53")
    ink(
        "743f38",
        [(1, -36), (-7, -49), (-9, -67), (-21, -73), (-27, -84)],
        (0.1, 1.8, 0.3),
    )


def sparks(f, x, y):
    age = (f - 248) / 24
    rng = variation("collision")
    with at(x, y):
        for i in range(43):
            a = rng.uniform(0, 6.283)
            v = rng.uniform(415, 2250)
            dx, dy = cos(a) * v, sin(a) * v - 200
            with at(dx * age, dy * age + 720 * age**2, 1, a * 57.296):
                length = max(1, 70 - 85 * age) * rng.uniform(0.2, 1.1)
                cast.blade(0, 0, 180, length, 2.35, "ff6a24")
                cast.blade(0, 0, 180, length * 0.86, 1, WHITE)
        if f <= 255:
            for i in range(9):
                cast.blade(
                    0,
                    0,
                    rng.uniform(0, 360),
                    rng.uniform(18, 42) * (256 - f),
                    1.8,
                    "ffbc4a",
                )
            cast.flare(0, 0, WHITE, 0.13 * (256 - f), -24)


def ratchet(s, gap):
    path("251a30", "0 -29 Q80 -60 93 -12 Q104 13 78 29 Q40 42 1 31", BLACK, 2)
    path("8c3640", "4 -31 Q83 -55 92 -7 Q74 -32 45 -25 46 -29")
    path("d96139", "28 -31 Q72 -45 90 -13 Q72 -33 45 -30")
    with at(14, 0, 1, 2 * (gap - 20)):
        path("5b242e", "0 -19 52 -11 62 -20 78 -11 84 3 69 14 55 9 0 18", BLACK, 2)
        for j in range(10):
            x = 17 + j * 4
            path("627787", [x - 4, -11, x - 1, -11, x + 5, 11, x + 2, 11], BLACK, 1.2)
            line("c7cec6", 0.8, [x - 3, -10, x, -5])
        for r, c in ((10, BLACK), (8, "8e4c42"), (5, "2e1824"), (3, "e56837")):
            oval(c, 67, -3, r)
        line(WHITE, 0.87, "61 -7 64 -10 69 -10")
    for i in range(12):
        x = 32 + i * 3
        line("120d1a", 0.8, [x, 17, x - 10, 28])


def ferrule():
    # Rim cut marks follow the axle, separate from the moving jaws.
    for a in range(0, 360, 12):
        with at(0, 0, 1, a):
            line("a6cbdf" if a > 180 else BLACK, 0.64, [24, 0, 26, 0])
    path("e1fffe", "-27 -2 Q-18 -33 12 -24 Q-17 -30 -27 -2")
    path("8e3028", "-18 -1 Q-9 22 14 9 Q-4 30 -18 -1")
    path("fff4c1", "-18 0 Q-12 -24 10 -15 Q-9 -20 -18 0")
    path("bde8dc", "-7 -5 1 -10 8 -4 7 5 -1 10 -9 4", BLACK, 1)
    path("2a4063", "-7 -2 0 1 7 -4 6 5 0 9 -6 5")
    line(ICE, 2, "-5 3 5 -3")


def palm(lag):
    rng = variation("palm")
    path("101326", "-68 -19 -24 -36 -4 -8 -42 15 -20 45 14 63 Q-41 57 -68 23")
    for j in range(54):
        x = rng.uniform(-65, -26)
        y = rng.uniform(-15, 44)
        tuft(
            x,
            y,
            rng.uniform(3, 15),
            10 + lag * 6,
            -3,
            rng.uniform(0.3, 2.5),
            rng.choice((BLACK, "3a3a51", "15182c", "20233c")),
        )
