from math import atan2, cos, degrees, pi, sin
from random import Random

from cast import GOLD, RUST, STEEL, blade
from pen import INK, WHITE, alpha, at, box, line, oval, path


def number():
    path(WHITE, "0 14 17 0 31 0 31 82 15 82 15 22 0 32")
    path(WHITE, "50 0 89 0 97 9 97 69 84 82 42 82 42 66 77 66 77 47 49 47 39 38 39 11")
    box("bc251f", 57, 15, 20, 17)


def aisle(t, vanish=625, level=338, twist=0, zoom=1):
    rng = Random(124)
    with at(vanish, level, zoom, twist):
        box("315570", -1600, -1100, 3200, 2100)
        for i in range(16):
            box(alpha("89c7cf", 0.06), -1500, -350 + 20 * i, 3000, 880 - 40 * i)
        path("466678", [-1850, 1150, -168, 87, 168, 87, 1850, 1150])
        box("528797", -180, -155, 360, 255)
        for j in range(-4, 5):
            line("234460", 4, [j * 36, -160, j * 36, 90])
            box("c0f8ec", j * 36 + 3, -117, 28, 119)
            line("467292", 3, [j * 36 + 4, -15, j * 36 + 27, -74])
        for j in range(-5, 6):
            line("233a54", 2, [j * 40, 88, j * 497, 1094])
            line("253849", 2, [j * 43, -139, j * 430, -1390])
        for d in (94, 109, 130, 159, 202, 269, 381, 591, 1030):
            line("243553", 3, [-d * 2, d, d * 2, d])
            line("96b4b8", 2, [-d * 2, d + 3, d * 2, d + 3])
            line("213d54", 6, [-d * 3, -1.35 * d, d * 3, -1.35 * d])
        for s in (-1, 1):
            with at(0, 0, s, 0, 1):
                for j in (0.38, 1.04):
                    for d in (120, 177, 267, 410, 636):
                        with at(d * j, -d, d / 180):
                            path(
                                "203952",
                                [-16, 0, -j * 73 - 21, -73, -j * 73 + 21, -73, 16, 0],
                            )
                            path(
                                "d1ffff",
                                [-10, -4, -j * 70 - 14, -70, -j * 70 + 14, -70, 9, -4],
                            )
                path("172239", "160 -136 1690 -1437 1690 906 160 87")
                for k in range(5):
                    slope = -0.79 + 0.25 * k
                    for i in range(12):
                        x = 161 * 1.164**i
                        shade = rng.choice(
                            [
                                "e26043",
                                "29939e",
                                "ab8e58",
                                "648885",
                                "d6c7ac",
                                "3e617e",
                                "6c3555",
                            ]
                        )
                        with at(x, x * slope, x / 900):
                            path(
                                shade,
                                [
                                    0,
                                    20,
                                    123,
                                    20 + slope * 123,
                                    123,
                                    197 + slope * 123,
                                    0,
                                    178,
                                ],
                            )
                            path(
                                "0b133c88",
                                [
                                    84,
                                    20 + slope * 84,
                                    123,
                                    20 + slope * 123,
                                    123,
                                    197 + slope * 123,
                                    84,
                                    190 + slope * 84,
                                ],
                            )
                            path(
                                "fffacd98",
                                [
                                    0,
                                    54,
                                    84,
                                    61 + slope * 84,
                                    84,
                                    90 + slope * 84,
                                    0,
                                    82,
                                ],
                            )
                            if i > 4:
                                oval("203842aa", 40, 123 + slope * 40, 24, 29)
                                blade(18, 137 + slope * 40, -32, 60, 7, "fff8c8")
                                line("ffffff7f", 3, [4, 20, 4, 176])
                    y = slope + 0.22
                    path(
                        "324963",
                        [
                            160,
                            160 * y,
                            1720,
                            1720 * y,
                            1720,
                            1720 * (y + 0.045),
                            160,
                            160 * (y + 0.045),
                        ],
                    )
                    line("ade5dd", 3, [160, 160 * y, 1720, 1720 * y])
                    for i in range(6):
                        x = 190 * 1.38**i
                        path(
                            "e0ba78",
                            [
                                x,
                                x * y,
                                x * 1.09,
                                x * 1.09 * y,
                                x * 1.09,
                                x * 1.09 * (y + 0.025),
                                x,
                                x * (y + 0.025),
                            ],
                        )
                path("0a143760", "160 -140 1500 -1220 1500 880 160 88")
                path("ff4726", "160 -143 1420 -1270 1420 -1200 160 -135")
                path("a2f6ff40", "71 110 99 110 721 890 493 890")
                for i in range(15):
                    y = rng.randint(130, 560)
                    box("b9ffff49", y * 0.72, y, y * 0.19, 2)
        for scale in (1, 1.4, 1.9, 2.6):
            oval("9dfbff10", 0, 0, 150 * scale, 118 * scale)
        for x in (-55, 55):
            line(INK, 3, [x, -590, x, -199])
        box(INK, -79, -219, 158, 122)
        box("bc251f", -76, -216, 152, 110)
        with at(-49, -202):
            number()
        box("d6ffff", -74, -104, 149, 4)
        path("bcffff10", "-112 -90 106 -90 480 520 -520 514")


def rush(t, focus=(640, 365), count=85, c="c9ffff", radius=240):
    rng = Random(571)
    with at(*focus):
        for i in range(count):
            d = radius + ((rng.uniform(0, 600) - t * 1750) % 600)
            with at(0, 0, 1, rng.randrange(360)):
                blade(
                    d,
                    0,
                    0,
                    rng.randrange(80, 670),
                    rng.uniform(0.5, 6),
                    alpha(c, rng.uniform(0.15, 0.85)),
                )


def burst(t, x, y, power=1, n=65):
    rng = Random(482)
    with at(x, y, power):
        for i in range(n):
            a = rng.random() * 2 * pi
            v = rng.uniform(150, 1330)
            vx, vy = v * cos(a), v * sin(a) - 270
            with at(
                vx * t,
                vy * t + 665 * t * t,
                rng.uniform(0.4, 1.6),
                degrees(atan2(vy + 1330 * t, vx)),
            ):
                if i % 3:
                    blade(
                        0,
                        0,
                        180,
                        max(5, 90 - 90 * t),
                        2.5,
                        rng.choice([GOLD, WHITE, "ff7137"]),
                    )
                else:
                    with at(0, 0, 1, t * v):
                        path(
                            rng.choice([STEEL, INK, "619798", RUST]),
                            "-9 -7 14 -6 6 11 -3 6",
                            INK,
                            1,
                        )
                        blade(-9, -6, 3, 22, 2, WHITE)


def stock(age, count, strength=1):
    """Dislodged boxes. Integrate a parabolic fall and damped rebounds."""
    rng = Random(116)
    for i in range(count):
        s = (-1, 1)[i % 2]
        start_x = rng.uniform(0, 135) if s == 1 else rng.uniform(1145, 1280)
        start_y = rng.uniform(22, 375)
        dx = rng.uniform(130, 480) * strength
        dy = rng.uniform(210, 542) * strength
        scale = rng.uniform(0.55, 1.34)
        floor = rng.uniform(565, 665)
        t = age - rng.uniform(0, 0.39)
        col = rng.choice(["db4b36", "297ca2", "f89634", "1fa69b"])
        if t < 0:
            continue
        hit = (dy + (dy * dy + 4 * 841 * (floor - start_y)) ** 0.5) / 1682
        bounce = t - hit
        x = start_x + s * dx * (min(hit, t) + min(0.55, max(0, bounce)) * 0.42)
        y = start_y - dy * t + 841 * t * t
        angle = s * min(t, hit) * (138 + dx)
        if bounce > 0:
            speed = (1682 * hit - dy) * 0.31
            y = floor + min(0, -speed * bounce + 841 * bounce * bounce)
            angle += (round(angle / 90) * 90 - angle) * min(1, bounce * 3)
        if y > floor - 90:
            oval("100b2957", x, floor + 30, scale * 39, 6)
        with at(x, y, scale, angle):
            path(col, "-19 -29 15 -29 15 29 -19 29", INK, 2)
            path("302238", "15 -29 26 -23 26 26 15 29", INK, 2)
            path("fff3b2", "-19 -27 13 -27 13 -21 -19 -19")
            path("fff0c0", "-19 -4 13 -14 13 -1 -19 9")
            oval(INK, 0, 4, 10, 10)
            blade(-7, 8, -34, 17, 4, WHITE)
            line("ffefd4", 1.3, "-13 21 7 21")


def smoke(t):
    rng = Random(422)
    for s in (-1, 1):
        for i in range(11):
            v = rng.uniform(138, 680)
            p = t - rng.random() * 0.32
            if p < 0:
                continue
            x = 566 + s * (95 + v * (1 - (1 - p * 0.65) ** 3))
            y = 593 - p * rng.uniform(22, 95)
            r = rng.uniform(41, 99) * min(1, p * 6)
            if r > 0:
                oval(alpha("bde2ed", 0.38 * max(0, 1 - p * 0.79)), x, y, r, r * 0.61)
                blade(
                    x,
                    y - r * 0.52,
                    0 if s == 1 else 180,
                    r * 1.75,
                    4,
                    alpha("faffec", 0.38 * (1 - p)),
                )
