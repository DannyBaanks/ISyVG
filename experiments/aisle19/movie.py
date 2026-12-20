"""PASILLO 19. A frame is a pure function of an integer time, even out of order."""

from math import cos, pi, sin
from random import Random

from cast import (
    FUR,
    GOLD,
    RUST,
    STEEL,
    beast,
    blade,
    chain,
    face,
    flare,
    guard,
    jaw,
    limb,
    paw,
    scarf,
    skull,
)
from pen import ICE, INK, WHITE, alpha, at, box, oval, path, point, program, start
from store import aisle, burst, rush, smoke, stock

SHOTS = (0, 60, 102, 138, 168, 210, 240, 269, 297, 324, 354, 384, 420, 457, 504, 576)
FPS = 24


def ease(a, b, x):
    u = max(0, min(1, (x - a) / (b - a)))
    return u * u * (3 - 2 * u)


def pulse(f, a, b, c):
    return ease(a, b, f) * (1 - ease(b, c, f))


def dust(t, qty=45):
    rng = Random(682)
    for i in range(qty):
        x = (rng.random() * 1370 - 65 * t) % 1370 - 40
        y = (rng.random() * 800 - t * rng.uniform(20, 100)) % 800 - 35
        blade(
            x,
            y,
            -54,
            rng.uniform(2, 10),
            rng.uniform(1, 3),
            rng.choice(["fdffce98", "ff722ccc", "45ffff88"]),
        )


def ground(x, y, w):
    oval("090c2588", x, y, w, 35)
    oval("0a0c20ac", x, y, w * 0.8, 15)
    blade(x - w, y, 0, w * 2, 9, "030824cb")


def shock(f, x, y, age, r=0):
    rng = Random(17)
    if age in (0, 1):
        bg, fg = (INK, WHITE) if age == 0 else ("ed2825", INK)
        box(bg, 0, 0, 1280, 720)
        with at(x, y):
            for i in range(76):
                blade(
                    0,
                    0,
                    rng.randrange(360),
                    rng.randrange(80, 1050),
                    rng.randrange(3, 43),
                    fg,
                )
            oval(None, 0, 0, 137, 134, bg, 22)
            blade(-412, 235, -30, 1120, 86, bg)
        return
    with at(x, y, 1, r):
        if age < 9:
            for i in range(15):
                blade(
                    0,
                    0,
                    rng.randrange(360),
                    rng.randrange(160, 617) * (9 - age) / 7,
                    rng.randrange(4, 18),
                    GOLD,
                )
            flare(0, 0, WHITE, 3 - age * 0.3)
        if age < 14:
            oval(
                None,
                0,
                0,
                age * 49,
                age * 38,
                alpha(WHITE, 0.7 - age / 20),
                max(1, 18 - age * 1.6),
            )
    burst((age - 1) / 24, x, y, 1.3, 105)


def trails(t, n=62):
    rng = Random(7)
    for i in range(n):
        blade(
            (rng.randrange(2400) - t * 2200) % 2400 - 750,
            rng.randrange(720),
            -3,
            rng.randrange(130, 790),
            rng.uniform(0.4, 7),
            rng.choice(["adfeff8a", "242349ac", "f7f7cf5b"]),
        )


def frame(f):
    if not 0 <= f < SHOTS[-1]:
        raise ValueError(f)
    t = f / FPS
    start("1c2541")
    bob = sin(t * 5)
    if f < 60:  # Meet
        u = ease(-10, 69, f)
        aisle(t, 539 + 113 * u, 340 - 12 * u, -2 + 3 * u, 1 + 0.27 * u)
        x = 886 + 83 * u - 46 * ease(33, 47, f)
        ground(x + 55, 550, 283)
        with at(x, 304 - 17 * u + 0.8 * bob, 0.98 + 0.08 * u):
            beast(t, 0.05 + 0.21 * ease(32, 47, f), 0.25 + 0.12 * bob, 3 * bob)
        x = 355 - u * 116
        ground(x, 619, 176)
        with at(x, 420 + 14 * ease(27, 48, f), 1.12):
            guard(
                t,
                0,
                5 + 3 * bob,
                ((-66, 63, -53, 119, 86), (65, 63, 113, 79, 28)),
                ((-74, 159), (91, 159)),
                wind=0.25,
            )
        if f >= 47:
            burst((f - 47) / 24, 631, 518, 0.34, 28)
    elif f < 102:  # A warning
        u = ease(60, 98, f)
        v = ease(75, 82, f)
        jig = sin(f * 2) * 9 * v
        aisle(t, 393, 412, 8, 2)
        with at(829 + jig, 311 + 59 * u, 2.35 + u * 0.95, -6 + u * 9):
            beast(t, 0.12 + 0.49 * u, 0.17 + 0.96 * v, 9 * bob - 21 * v)
        rush(t, (551, 347), 65, "fff8cf", 390 - 210 * v)
    elif f < 138:  # Counter
        v = ease(118, 137, f)
        aisle(t, 920, 529, -9, 2.3)
        with at(561 - 152 * v, 452 + 68 * v, 5.2 + 5 * v, 6 - 19 * v):
            with at(0, 50):
                scarf(t, 0.94)
            face(t, 1 - pulse(f, 110, 112, 115))
            if f >= 119:
                flare(39, -12, ICE, 0.06 + 0.41 * pulse(f, 119, 130, 137))
            if f >= 127:
                # Armor floods over the cheek; the first ratchet seats under the eye.
                m = ease(127, 137, f)
                with at(-22, 5, m, -16):
                    path(INK, "-60 -59 -18 -40 62 -15 7 23 -45 28")
                    path(GOLD, "-61 -59 -13 -37 51 -17 6 7 -37 -8")
                    path(RUST, "-59 -47 27 -11 -34 19")
                    oval(STEEL, 0, 0, 21, 21, INK, 3)
                    oval(GOLD, 0, 0, 14, 14, INK, 3)
                    flare(0, 0, ICE, 0.64)
        if f >= 130:
            burst((f - 130) / 24, 320, 361, 1.3, 75)
        if v:
            rush(t, (790, 321), 38, ICE, 670 - v * 290)
    elif f < 168:  # The first latch
        v = ease(138, 155, f)
        aisle(t, 1122, 212, 12, 1.8)
        box("13142988", 0, 0, 1280, 720)
        with at(277 + 131 * v, 550 - 186 * v, 2.8 + 0.95 * v, -32 + v * 24):
            chain((-218, 52), (0, 0), 51 - 25 * v, 0.85)
            limb((-162, -4), (0, 0), 24)
            jaw(4 + 29 * ease(144, 151, f) - 24 * pulse(f, 151, 155, 162), 0.9)
        rush(t, (444, 334), 40, ICE, 399)
        if f >= 155:
            burst((f - 155) / 24, 830, 313, 0.89, 80)
    elif f < 210:  # Ignition
        v = ease(168, 199, f)
        z = 4.6 - 2.77 * v
        aisle(t, 690, 496, -6, 1.4)
        box("20153785", 0, 0, 1280, 720)
        with at(520, 307, z, -11 + 12 * v), at(0, 173):
            guard(
                t,
                1,
                0,
                (
                    (-78, 32, -140, 20 - 72 * v, 196),
                    (76, 41, 146, 16 - 82 * v, -28),
                ),
                opening=6 + 25 * ease(171, 183, f) + 4 * bob,
                wind=1,
            )
        rush(t, (587, 288), 67, ICE, 230 + 202 * v)
        if f < 184:
            box(alpha("feefbd", 1 - ease(168, 174, f)), 0, 0, 1280, 720)
        burst((f - 168) / 24, 635, 346, 1.5, 58)
    elif f < 240:  # Charge
        u = (f - 210) / 30
        run = ease(212, 244, f)
        aisle(t, 490 + run * 550, 300, 4, 1.2 + run * 0.71)
        x = 1116 - 368 * run
        ground(x, 606, 325)
        with at(x, 324 - 109 * sin(u * pi), 1.23, 5 - 14 * run):
            beast(t, 0.32 + 0.47 * run, 1, -47, 31 * sin(u * pi * 2), 24 * sin(u * pi))
        with at(129 + run * 142, 470 + 22 * run, 1.04):
            guard(
                t,
                1,
                21,
                ((-85, 29, -143, 64, 160), (54, 65, 108, 30, -17)),
                ((-104, 128), (103, 128)),
                35,
                1,
            )
        stock(u * 1.2, 12)
        trails(t)
    elif f < 269:  # Impact at the tips of the teeth
        v = ease(240, 248, f)
        j = max(0, 1 - (f - 248) / 19) if f >= 248 else 0
        with at(31 * j * sin(f * 2), 21 * j * cos(f * 3)):
            aisle(t, 640, 393, -13, 2)
            box("1f172e77", -50, -50, 1380, 820)
            with at(1298 - 247 * v, 160 + 19 * bob, 1.83, 6):
                skull(t, 0.92)
            recoil = ease(251, 269, f)
            with at(
                128 + 190 * v - 157 * recoil,
                579 - 147 * v + 86 * recoil,
                2.42,
                -16 - 14 * recoil,
            ):
                limb((-240, 0), (0, 0), 26)
                jaw(34 - 13 * ease(246, 249, f), 0.95)
            with at(
                1199 - 291 * v - 67 * recoil,
                300 + 48 * v + 71 * recoil,
                2.42,
                -9 - 11 * recoil,
            ):
                path(FUR, "-23 -56 210 -77 277 68 0 55", INK, 4)
                paw()
            rush(t, (630, 342), 99, WHITE, 158)
            if f >= 248:
                shock(f, 636, 334, f - 248)
    elif f < 297:  # Recoil
        u = ease(266, 290, f)
        aisle(t, 491 + u * 447, 275, -6 + u * 6, 1.6)
        ground(786 - 418 * u, 600, 267)
        with at(786 - 418 * u, 410 + 65 * u, 1.15):
            guard(
                t,
                1,
                -28 + 46 * u,
                ((-88, 7, -133, -35 + 117 * u, 170), (78, 7, 145, 35, -20)),
                ((-123, 151 - 52 * u), (103, 151 - 52 * u)),
                18,
                1,
            )
        stock((f - 269) / 24 + 0.19, 14, 0.71)
        burst((f - 269) / 24, 802 - 418 * u, 580, 0.89, 74)
        if f < 284:
            trails(t, 37)
    elif f < 324:  # Cast
        v = ease(301, 325, f)
        x = 236 + v * 965
        y = 435 - 173 * v - 95 * sin(pi * v)
        aisle(t, 305 - 172 * v, 338, -9, 1.9)
        box("2013368d", 0, 0, 1280, 720)
        chain((-92, 621), (x, y), 149 * (1 - v), 1.8)
        with at(x, y, 1.42 + 1.55 * sin(pi * v), -38 + 47 * v):
            jaw(14 + 24 * v, 1)
        trails(-t, 83)
        if f >= 310:
            burst((f - 310) / 24, 235, 388, 0.6)
    elif f < 354:  # Catch
        v = ease(323, 331, f)
        j = pulse(f, 330, 332, 345)
        aisle(t, 245, 264, 5, 2)
        with at(849 - j * 49, 320, 2.35, -3):
            path(FUR, "-24 -48 219 -114 245 72 18 63", INK, 3)
            paw()
        x = 57 + v * 443 - 38 * j
        chain((-124, 485), (x, 370), 84 - j * 77, 1.34)
        with at(x, 370, 2.18, -7):
            jaw(36 - 25 * ease(329, 333, f) + 2 * j, 0.81)
        rush(t, (679, 340), 66, WHITE, 250)
        if f >= 332:
            shock(f, 680, 330, f - 332)
    elif f < 384:  # The weight transfers to the back foot
        v = ease(360, 376, f)
        aisle(t, 593 + v * 213, 327, -7 + 11 * v, 1.04)
        bx = 996 - 178 * v
        ground(bx + 91, 566, 260)
        with at(bx, 321 - 49 * v, 1, -12 * v):
            beast(t, 0.64, 0.4 + v * 0.58, -59)
            with at(120, 5, 1, -69 + 0.64 * 81):
                end = point(-340, 0)
        ground(277, 607, 241)
        with at(277, 466 - 31 * v, 1.15):
            with at(0, 0, 1, 23 - 53 * v):
                hand = point(150, -93)
            guard(
                t,
                1,
                23 - 53 * v,
                ((-84, 39, -140, 15, 210), (91, 24, 150, 18, -7)),
                ((-104, 110 + 30 * v), (124, 110 + 30 * v)),
                26,
                1,
                links=True,
                throw=True,
            )
        chain(hand, end, 124 * (1 - ease(354, 364, f)), 0.95)
        with at(*end, 0.92, -5):
            jaw(12, 0.42)
        if f >= 364:
            burst((f - 364) / 24, *hand, 0.46, 34)
    elif f < 420:  # Sling
        v = (f - 384) / 36
        x = 820 - 226 * v
        y = 295 - 650 * v + 767 * v * v
        aisle(t, 618 + 384 * v, 378, 9 - 27 * v, 1.39)
        with at(x, y, 1.18, -12 - v * 150):
            beast(
                t,
                0.64 + 0.14 * v,
                0.98,
                -59 + v * 48,
                33 * sin(pi * 2 * v),
                -42 * sin(pi * v),
            )
            with at(120, 5, 1, -69 + (0.64 + 0.14 * v) * 81):
                end = point(-339, 0)
        chain((-80, 690), end, 12 + 94 * v, 1.22)
        with at(*end, 1, -51 * v):
            jaw(13, 0.6)
        stock(v * 1.25, 10, 1.3)
        rush(t, (523, 336), 115, WHITE, 185)
    elif f < 457:  # Shattered tiles
        age = f - 420
        u = ease(420, 437, f)
        j = (1 - u) * 22
        with at(j * cos(f * 3), j * sin(f * 2)):
            aisle(t, 655, 313, 3, 1.26)
            ground(596, 596, 420)
            with at(
                674, 415 - 41 * pulse(f, 420, 425, 434) + 17 * u, 1.1, -162 + u * 7
            ):
                beast(
                    t,
                    0.92 - 0.45 * u,
                    0.92 - 0.9 * u,
                    14 * u,
                    28 * sin(age * 0.51) * (1 - u),
                    -45 * u,
                )
            for s in (1, -1):
                with at(558, 576, s, 0, 1):
                    path(
                        INK,
                        "0 0 227 -21 163 12 432 47 270 40 315 97 223 41 114 21 173 -8",
                    )
            smoke(age / 24)
            stock(age / 24, 17, 0.88)
            shock(f, 516, 540, age)
    elif f < 504:  # Retrieve
        v = ease(457, 489, f)
        aisle(t, 801 - 239 * v, 435, -6, 1.8)
        box("16203294", 0, 0, 1280, 720)
        x = 1486 - 1019 * v
        y = 521 - 212 * v - 116 * sin(v * pi)
        chain((-40, 482), (x, y), 89 - 49 * v, 1.62)
        with at(91, 460, 2.68, -22):
            limb((-117, 3), (148, 0), 26)
        with at(x, y, 2.37, -180 + 173 * v):
            jaw(21 + 13 * bob - 12 * pulse(f, 485, 490, 495), 0.62)
        if f > 488:
            burst((f - 488) / 24, x, y, 0.88)
    else:  # Three locks
        v = ease(504, 535, f)
        up = ease(507, 528, f)
        aisle(t, 700, 584 - 59 * v, -4 + v * 4, 1.34)
        box("240d2d57", 0, 0, 1280, 720)
        # Emergency light spills over the damaged aisle.
        box(alpha("da1a25", 0.13 + 0.08 * sin(t * 6)), 0, 0, 1280, 720)
        stock(2.12, 17, 0.88)
        with at(617, 771 - 193 * v, 2.55 - 0.93 * v, 4 - 6 * v):
            guard(
                t,
                1,
                0,
                (
                    (-76, 43, -159, 70 - 114 * up, 195 + 21 * up),
                    (82, 47, 161, 70 - 118 * up, -11 - 18 * up),
                ),
                ((-109, 148), (128, 148)),
                9 + 25 * up + 2 * bob,
                1,
            )
        if f >= 524:
            burst((f - 524) / 24, 603, 449, 1.25, 96)
        if f >= 504:
            with at(0, 0):
                chain((-71, 477), (665, 885), 51 + 34 * bob + 280 * (1 - v), 2.6)
                chain((1412, 459), (846, 862), -34 + 29 * bob + 258 * (1 - v), 2.05)
    if f not in (248, 249, 332, 333, 420, 421):
        dust(t, 82 if f > 420 else 38)
    if f < 9 or f >= 563:
        box(
            alpha(INK, 1 - ease(0, 9, f) if f < 9 else ease(563, 575, f)),
            0,
            0,
            1280,
            720,
        )
    return program()
