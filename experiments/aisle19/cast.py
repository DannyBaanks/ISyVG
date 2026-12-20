"""Original designs, in local joint coordinates. Angles in degrees."""

from math import atan2, degrees, hypot, sin

from pen import ICE, INK, RED, WHITE, alpha, at, box, line, oval, path

GOLD = "ffab32"
RUST = "ba4424"
DEEP = "532234"
STEEL = "495570"
SHINE = "b5e5e3"
BONE = "f7eaca"
FUR = "202137"
FUR2 = "383e57"


def blade(x, y, angle, length, wide, c=WHITE):
    with at(x, y, 1, angle):
        path(c, [0, 0, length * 0.22, -wide, length, 0, length * 0.18, wide * 0.36])


def flare(x, y, c, m=1, r=-8):
    with at(x, y, m, r):
        for i in (4, 3, 2, 1):
            oval(alpha(c, 0.08), 0, 0, 17 * i, 7 * i)
        path(c, "-156 0 -19 -2 -6 -5 -1 -35 2 -4 21 -2 135 0 7 3 1 29 -3 3")
        oval(WHITE, 0, 0, 6, 4)


def chain(a, b, sag=0, size=1, phase=0):
    x, y = a
    u, v = b
    n = max(2, int((hypot(u - x, v - y) + abs(sag) * 0.85) / (21 * size)))
    line(INK, 6 * size, [x, y, "Q", (x + u) / 2, (y + v) / 2 + 2 * sag, u, v])
    for i in range(n):
        t = (i + 0.5) / n
        with at(
            x + (u - x) * t,
            y + (v - y) * t + 4 * sag * t * (1 - t),
            size,
            degrees(atan2(v - y + 4 * sag * (1 - 2 * t), u - x)),
        ):
            if (i + phase) % 2:
                line(INK, 9, [-13, 0, 13, 0])
                line("8498a6", 4, [-12, -1, 12, -1])
            else:
                oval(None, 0, 0, 14, 7, INK, 8)
                oval(None, 0, 0, 14, 7, "707d98", 4)
                line(WHITE, 1.6, [-10, -5, 3, -7])


def jaw(gap=25, lit=0, head=False):
    # hinge at zero, teeth point inward, exterior steel spine
    oval(INK, 34, 0, 58, 39)
    oval(DEEP, 46, 0, 45, 28)
    for side in (-1, 1):
        with at(0, 0, 1, 0, side):
            with at(0, 0, 1, gap):
                path(INK, "-13 2 -12 34 Q37 60 111 32 L143 15 139 -2 74 12 23 -1")
                for i in range(8):
                    x = 22 + 15 * i
                    y = 17 - ((i - 3) * 0.9) ** 2
                    h = 17 + 6 * (i % 3 == 0)
                    path(SHINE, [x - 6, y + 3, x + 4, y - h, x + 9, y + 3], INK, 2)
                    path(WHITE, [x - 4, y, x + 4, y - h + 3, x + 1, y])
                path(STEEL, "-14 14 Q68 29 142 1 140 18 Q90 52 13 47 -17 36", INK, 3)
                path("25304b", "-12 27 Q59 52 141 10 126 25 81 43 5 48")
                path(GOLD, "-6 25 38 34 101 28 62 42 6 42", INK, 2)
                path(WHITE, "33 33 83 29 54 34")
                line(SHINE, 2, "11 18 Q77 26 140 3")
                for x in (9, 23, 37, 51):
                    line(INK, 3, [x, 32, x - 5, 41])
                for x, y in [(118, 20), (70, 31)]:
                    oval(INK, x, y, 3)
                    oval(WHITE, x - 1, y - 1, 1)
    if head:
        path(INK, "-44 -52 -11 -66 37 -53 69 -20 44 5 4 12 -36 32 -53 -5")
        path(RUST, "-53 -26 -34 -54 5 -61 49 -42 69 -25 8 -26 -29 8", INK, 3)
        path(GOLD, "-51 -35 -22 -59 16 -59 46 -42 -4 -45 -32 -19")
        path(WHITE, "-51 -35 -22 -60 11 -60 -19 -55")
        path(ICE, "-4 -18 59 -24 37 -12 8 -10")
        for y in (-33, -21, -9):
            path(INK, [-70, y - 15, -31, y - 6, -35, y + 4])
    oval(INK, 0, 0, 26)
    oval(STEEL, 0, 0, 21)
    oval(INK, 0, 0, 17)
    oval(GOLD, 0, 0, 12)
    oval(INK, 0, 0, 8)
    line(ICE, 3, [-4, 2, 4, -2])
    if lit > 0:
        flare(32 if head else 0, -18 if head else 0, ICE, lit)


def face(t, blink=1):
    # faces right
    path(
        "d06541",
        "-38 -54 12 -62 49 -44 53 -12 66 3 55 8 51 31 44 45 6 40 -22 68 -49 21",
        INK,
        3,
    )
    path("ffba75", "-17 -28 39 -52 50 -34 53 -11 63 3 51 6 48 30 42 42 22 37 0 11 8 0")
    path("ffe09d", "43 -26 52 -10 61 2 51 3 47 -3 31 -6")
    path("994048", "11 -7 47 -20 44 -2 28 5 20 2")
    with at(32, -10, 1, -15, max(0.04, blink)):
        path(WHITE, "-18 -5 Q-5 -9 14 -5 13 3 7 6 -6 4", INK, 1.4)
        oval(INK, 6, 0, 5, 6)
        oval(ICE, 7, 0, 2.7, 4)
        oval(INK, 8, 0, 1.4, 3)
        oval(WHITE, 5, -2, 1.5)
    path(INK, "-10 -30 12 -22 48 -24 24 -18 8 -18")
    line(INK, 1.6, "34 20 47 17 51 18")
    line(DEEP, 1, "40 24 46 23")
    path(WHITE, "10 8 24 5 17 9")
    for i in range(4):
        line(DEEP, 0.9, [8 + 3 * i, 12, 12 + 3 * i, 8])
    path(
        INK,
        "-37 31 -58 14 -49 12 -76 -4 -55 -2 -87 -38 -54 -30 -72 -55 -39 -53 -66 -83 -18 -72 -31 -95 9 -74 26 -90 28 -73 59 -75 48 -62 79 -64 51 -42 63 -38 32 -22 33 -42 1 -16 6 -39 -18 1 -19 -16 -34 15",
    )
    path(
        "294464",
        "-69 -39 -46 -32 -58 -49 -17 -44 -41 -69 -7 -58 -17 -77 17 -58 41 -68 31 -50 8 -48 -18 -22 -7 -44 -24 -30 -45 -32",
    )
    path("62a2b2", "-67 -81 -21 -71 -9 -60 -32 -66 -12 -51 -31 -57")
    path(ICE, "-76 -36 -53 -30 -68 -52 -45 -43 -61 -47 -44 -25")
    path("ed8556", "-23 12 Q-49 -9 -33 -16 Q-26 -18 -18 -7", INK, 2)
    oval(GOLD, -29, 8, 4, 4, INK, 1)
    line(WHITE, 1.4, "53 -10 65 3 55 6")


def scarf(t, wind):
    for i in (-1, 1):
        L = 135 + wind * 66 + i * 24
        y = sin(t * 6 + i) * 21 + i * 28 + 24 - 37 * wind
        path(
            "c71e34",
            [
                -10,
                0,
                "Q",
                -80,
                -32,
                -L * 0.72,
                y,
                -L,
                y - 13,
                -L + 19,
                y + 3,
                -L - 15,
                y + 22,
                "Q",
                -110,
                y - 4,
                -84,
                21,
                -22,
                25,
            ],
            INK,
            3,
        )
        blade(-L, y - 12, 9, 45, 4, "ff6043")
    path("e0252b", "-55 -18 -31 -14 14 2 51 -9 37 21 8 28 -41 17", INK, 3)
    path("ff6530", "-56 -18 13 3 50 -9 14 11")
    path("711731", "-42 -2 25 17 -25 12 7 26 -36 17")


def leg(length, foot):
    L = length
    path(
        "2b3048",
        [
            -26,
            -12,
            24,
            -10,
            20,
            L * 0.55,
            24,
            L * 0.67,
            16,
            L,
            -19,
            L,
            -24,
            L * 0.76,
            -19,
            L * 0.65,
        ],
        INK,
        4,
    )
    path(INK, [-23, 3, -3, 23, -8, L * 0.56, 14, L * 0.5, -8, L * 0.78, 1, L, -19, L])
    line("59728b", 3, [19, 2, 13, L * 0.58, 21, L * 0.68])
    with at(0, L, 1, foot):
        path(INK, "-21 -14 17 -18 21 -6 45 4 46 16 -23 16")
        path("47536b", "-20 -11 13 -17 21 -4 -5 -7 -18 5")
        box(RUST, -20, 9, 64, 4)


def limb(a, b, width, sleeve=False):
    x, y = a
    u, v = b
    with at(x, y, 1, degrees(atan2(v - y, u - x))):
        l = hypot(u - x, v - y)
        with at(0, 0, l / 100, 0, width / 22):
            path(
                GOLD if sleeve else "333b59",
                "-9 -16 4 -24 45 -19 56 -13 71 -18 99 -13 103 16 79 21 61 19 40 25 4 22 -11 10",
                INK,
                3,
            )
            path(
                RUST if sleeve else INK,
                "-9 1 13 13 53 9 29 20 85 11 66 5 97 8 98 17 36 23 1 20",
            )
            path("ffe99a" if sleeve else "75849e", "-7 -17 8 -22 43 -17 1 -15 -5 -6")
            path(INK, "73 -20 100 -16 104 17 81 22")
            line(ICE, 3, "82 -17 87 18")
            if sleeve:
                oval(INK, 26, -3, 12, 12)
                blade(18, 1, -25, 16, 5, GOLD)


def guard(
    t,
    mode=1,
    lean=0,
    arms=((-83, 36, -129, 9, 198), (85, 40, 132, 5, -24)),
    legs=((-85, 165), (99, 165)),
    opening=26,
    wind=0,
    blink=1,
    links=True,
    throw=False,
):
    # hip at 0,0. Foot targets and elbow/wrist positions relative to shoulder.
    for dx, dy in legs:
        # A knee on the forward side of the hip-to-ankle line.
        bend = min(55, max(0, 170 - dy) * 0.8)
        kx, ky = dx * 0.5 + bend, dy * 0.5 - bend * dx / dy
        if bend > 6:
            limb((0, 0), (kx, ky), 27)
            oval("2b3048", kx, ky, 23, 22, INK, 3)
            line(STEEL, 3, [kx + 9, ky - 14, kx + 18, ky - 3])
        else:
            kx = ky = 0
        a = -degrees(atan2(dx - kx, dy - ky))
        with at(kx, ky, 1, a):
            leg(hypot(dx - kx, dy - ky), -a)
    with at(0, 0, 1, lean):
        with at(0, -111):

            def arm(j):
                ex, ey, x, y, r = arms[j]
                sign = 1 if j else -1
                if links and mode:
                    chain((0, 111), (x, y), 92 + sin(t * 7 + j) * 26, 0.62)
                limb((sign * 33, 5), (ex, ey), 22, True)
                limb((ex, ey), (x, y), 18)
                with at(x, y, 0.8, r):
                    if mode and not (j and throw):
                        jaw(opening, wind * 0.52)
                    else:
                        path(INK, "-12 -14 8 -20 25 -11 22 13 -6 16")
                        for i in range(3):
                            line(STEEL, 3, [7 + i * 5, -13, 5 + i * 5, 0])

            arm(0)
            path(
                GOLD,
                "-54 -3 -24 -20 19 -18 51 -4 48 37 32 82 42 101 -41 105 -34 60 -55 32",
                INK,
                4,
            )
            path(RUST, "-49 -5 -20 15 -29 37 13 78 -23 73 18 91 -36 96 -31 61 -50 31")
            path("ffe090", "-43 -11 -14 -18 14 -13 43 -5 44 2 -12 -8")
            path(INK, "0 1 28 -5 21 94 6 93")
            path("222536", "-43 23 42 14 38 69 -35 76", INK, 3)
            path("485066", "-40 25 35 18 19 25 -37 31")
            line(ICE, 2, "-35 66 35 60")
            line(WHITE, 4, "-18 42 -13 38 -13 56")
            line(WHITE, 4, "5 55 14 38 10 35 2 36 0 43 9 44")
            box(INK, -40, 93, 80, 19)
            box(STEEL, -7, 96, 18, 12)
            box(INK, -3, 99, 10, 6)
            arm(1)
            if mode:
                with at(0, -58, 0.86, -8 + sin(4 * t) * 3):
                    jaw(opening * 0.65, 0.6, True)
            else:
                with at(0, -62, 0.86, -3):
                    face(t, blink)
            with at(-3, -13):
                scarf(t, wind)


def skull(t, roar=0, glow=1):
    # vertical hinge opens behind cheek plates
    for s in (-1, 1):
        with at(75 * s, -69, 1, 0):
            oval(INK, 0, 0, 33, 37)
            oval(FUR2, 0, 0, 26, 30)
            oval(INK, -3, 3, 19, 19)
    path(
        INK,
        "-104 -50 -51 -101 -30 -97 4 -119 1 -106 51 -103 100 -62 118 -3 103 -14 127 45 99 32 101 89 71 66 53 124 -57 119 -105 47 -123 56 -106 -11 -116 -5",
    )
    path(
        "651632",
        [
            -54,
            32,
            49,
            26,
            43,
            96 + roar * 46,
            12,
            115 + roar * 43,
            -27,
            106 + roar * 42,
        ],
    )
    with at(0, roar * 41):
        path("c62134", "-30 107 Q-12 66 30 104 10 112")
        path(
            "a87d73",
            "-52 56 -30 85 -14 105 19 101 49 65 36 112 17 127 -24 124 -48 96",
            INK,
            4,
        )
        for i in range(-3, 4):
            x = i * 11
            y = 112 - abs(i) * 5
            path(BONE, [x - 7, y, x, y - 13 - 13 * (abs(i) == 3), x + 6, y], INK, 1)
    path(
        "ae8c78",
        "-85 -14 -74 -59 -44 -87 7 -97 46 -87 80 -57 89 -6 78 34 60 30 48 50 39 35 32 58 -31 58 -50 38 -69 42 -68 27 -83 19",
        INK,
        4,
    )
    path(
        BONE,
        "-81 -16 -73 -59 -44 -84 6 -95 51 -80 70 -53 70 -31 54 -38 27 13 39 27 32 41 11 36 -18 44 -32 27 -49 32 -54 17 -75 18",
    )
    path(WHITE, "-78 -20 -70 -62 -34 -84 13 -91 -23 -67 -33 -47 -64 -53")
    path("d7b696", "-19 -16 -6 -64 6 -68 -5 -26 15 -53 12 -6 6 7")
    for s in (-1, 1):
        with at(0, 0, s, 0, 1):
            path(INK, "14 -11 26 -32 49 -47 67 -43 70 -20 60 -4 39 7 22 3")
            path("622339", "18 -11 40 -34 61 -39 47 -14 30 0")
            path(RED, "24 -10 58 -30 47 -13 31 -6")
            flare(40, -16, RED, glow * 0.56, -19)
            path(INK, "7 18 5 6 16 9 25 23 19 34 8 28")
            line("604446", 1.5, "62 -63 48 -53 55 -49 40 -42")
            for i in range(4):
                x = 6 + i * 11
                y = 51 - i * 3
                path(
                    WHITE,
                    [x - 6, y - 3, x + 4, y + 18 + 24 * (i == 3), x + 9, y - 6],
                    INK,
                    1.8,
                )
            path("8c4e4b", "46 0 52 18 46 10 42 26 39 9")
            line(INK, 1.4, "64 1 59 9 63 8 61 18")
    path("9a6251", "-9 -92 3 -68 -6 -60 5 -33 0 -59 12 -63")
    path(INK, "-2 7 -6 24 -1 34 4 26")
    line(INK, 1.5, "-25 34 -10 41 0 39 11 42 31 34")


def paw():
    path(
        FUR,
        "95 -36 22 -69 -11 -58 -54 -39 -74 -11 -72 14 -48 39 -29 54 35 63 83 32",
        INK,
        5,
    )
    path(FUR2, "78 -40 24 -63 -3 -54 26 -56 -20 -35 -33 -17 10 -34 -6 -15")
    for i in range(4):
        with at(-39 + abs(i - 1.5) * 14, -44 + 28 * i, 1, 18 - i * 12):
            oval(INK, 0, 0, 27, 20)
            path("3b4562", "-17 -13 5 -18 30 -11 -1 -9 -11 3")
            path("c28364", "-11 -9 Q-66 -15 -87 27 Q-45 3 -13 12", INK, 3)
            path(WHITE, "-14 -8 Q-59 -12 -83 24 Q-53 0 -29 2")


def beast(t, swipe=0, roar=0, bow=0):
    # front three-quarter, facing left; shoulder origin
    for x, y in ((173, 46), (300, 13)):
        with at(x, y):
            path(
                FUR,
                "-84 -60 30 -77 77 41 62 96 68 82 69 196 83 187 57 252 -71 246 -59 213 -34 200 -53 80",
                INK,
                6,
            )
            path(FUR2, "40 -24 68 46 55 88 62 158 31 73 48 89")
            for j in range(3):
                blade(-45 + 27 * j, 226, 151, 49, 10, BONE)
    path(
        FUR,
        "-156 -44 -119 -132 -124 -107 -76 -175 -77 -156 -13 -202 -24 -177 39 -216 122 -188 109 -200 234 -141 219 -166 315 -85 306 -110 364 -5 349 -14 369 65 274 112 220 88 212 117 143 169 144 149 83 195 -46 166 -136 81",
        INK,
        6,
    )
    path(
        FUR2,
        "-122 -124 -72 -172 -78 -151 -16 -197 -35 -161 43 -211 121 -185 107 -196 228 -138 218 -160 307 -87 206 -125 236 -94 106 -153 127 -124 30 -150 44 -137 -67 -125",
    )
    path(
        "6ca3ac",
        "-100 -161 -76 -174 -81 -154 -14 -200 -40 -166 35 -214 126 -186 43 -203 -4 -172 8 -183 -81 -142",
    )
    path(
        INK,
        "-99 67 22 78 120 36 104 69 226 24 205 51 314 33 242 98 156 128 86 185 -35 160",
    )
    with at(-97, 92, 1, -60 + sin(t * 5) * 5):
        path(FUR, "-188 -54 12 -78 99 -28 60 55 -129 66 -171 22", INK, 4)
        with at(-162, 0):
            paw()
    with at(-92, -16 + bow, 1.08, -17 + sin(5 * t) * 4):
        skull(t, roar)
    with at(120, 5, 1, -69 + swipe * 81):
        path(
            FUR,
            "97 -43 48 -88 5 -101 -63 -77 -42 -94 -173 -68 -154 -83 -266 -41 -301 26 -188 65 -209 84 -116 73 -120 89 -19 87 49 67",
            INK,
            5,
        )
        path(
            FUR2,
            "65 -66 18 -92 -72 -70 -48 -84 -195 -45 -127 -47 -172 -23 -59 -45 -75 -22 -9 -59",
        )
        path(INK, "-245 32 -146 46 -159 28 -45 59 -79 36 48 64 -120 86 -107 65 -220 75")
        with at(-248, 1, 1.25, 16):
            paw()
