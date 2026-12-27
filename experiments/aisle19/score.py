"""All sounds synthesized offline at 48 kHz. Cue positions in frames."""

import wave
from math import pi

import numpy as np
from scipy.signal import butter, sosfilt

SR = 48000


def compose(file):
    bus = np.zeros((24 * SR, 2))
    rng = np.random.default_rng(1919)

    def time(d):
        return np.arange(round(SR * d)) / SR

    def mix(f, w, pan=0):
        i = int(f * SR / 24)
        n = min(len(bus) - i, len(w))
        if n <= 0:
            return
        sig = (
            w[:n]
            * np.minimum(1, np.arange(n) / 32)
            * np.minimum(1, np.arange(n)[::-1] / 360)
        )
        bus[i : i + n] += sig[:, None] * np.sqrt([1 - pan, 1 + pan])

    def tone(t, hz):
        return np.sin(2 * pi * hz * t)

    def air(t, lo, hi):
        sos = butter(2, (lo, hi), btype="bandpass", fs=SR, output="sos")
        return sosfilt(sos, rng.standard_normal(len(t)))

    def bell(f, h, v, pan=0):
        t = time(1.1)
        y = sum(
            tone(t, h * k) * np.exp(-t * (5 + k)) * a
            for k, a in [(1, 0.6), (2.03, 0.21), (3.51, 0.18), (4.78, 0.15)]
        )
        mix(f, y * v, pan)
        mix(f + 5, y * v * 0.21, -pan)

    def steel(f, v, pan):
        t = time(0.9)
        mix(
            f,
            v
            * (
                air(t, 1700, 8600) * np.exp(-t * 56)
                + 0.49 * tone(t, 248) * np.exp(-t * 38)
            ),
            pan,
        )
        for k, a in ((417, 0.37), (1114, 0.31), (2481, 0.15)):
            bell(f, k, v * a, pan)

    def boom(f, v):
        t = time(1.35)
        mix(
            f,
            v
            * (
                np.tanh(1.9 * tone(t, 38 + 106 * np.exp(-t * 23))) * np.exp(-t * 4.8)
                + air(t, 90, 940) * np.exp(-t * 6) * 2.7
                + air(t, 900, 6540) * np.exp(-t * 34) * 0.93
            ),
        )

    def swoop(f, d, v, pan):
        t = time(d / 24)
        e = np.sin(pi * t / t[-1]) ** 2
        mix(f, (air(t, 135, 810) * 2 + air(t, 901, 6900) * e * 0.44) * e * v, pan)

    def growl(f, v):
        t = time(1.7)
        hz = 52 + 38 * np.sin(pi * t / 1.7) + 7 * tone(t, 14) + 3 * tone(t, 32)
        p = 2 * pi * np.cumsum(hz) / SR
        y = np.tanh(sum(np.sin(p * k) / k**0.57 for k in range(1, 15)) * 2)
        mix(
            f,
            (y * 0.47 + air(t, 102, 1180) * 2) * np.sin(pi * t / 1.7) ** 1.4 * v,
            0.38,
        )

    # Fluorescent hum, then low strings and a three-note ostinato.
    t = time(24)
    mix(0, 0.022 * tone(t, 120) + 0.12 * air(t, 140, 1200) + 0.027 * tone(t, 60))
    for f in (
        4,
        41,
        104,
        117,
        143,
        168,
        191,
        211,
        276,
        300,
        350,
        380,
        465,
        492,
        504,
        526,
        539,
    ):
        h = [293.66, 220, 207.65, 146.83][(f // 24) % 4]
        bell(f, h, 0.145, 0.32 * (-1) ** (f // 12))
    for f in range(0, 554, 12):
        if 97 <= f <= 136 or 235 < f < 266 or 407 < f < 456:
            continue
        t = time(0.67)
        h = [36.71, 36.71, 43.65, 41.20][(f // 48) % 4]
        p = sum(tone(t, h * k + 0.12 * k) / k for k in range(1, 8))
        mix(f, p * np.exp(-t * 6) * (0.16 if f >= 144 else 0.08))
        if f % 24 == 0:
            boom(f, 0.22)
        if 155 < f < 405:
            mix(f + 6, air(t, 4300, 10300) * np.exp(-t * 48) * 0.12, 0.4)
    for f in (47, 79, 168, 248, 269, 332, 364, 420, 490, 526):
        boom(f, 1.22 if f in (248, 332, 420) else 0.61)
    for f in (
        128,
        144,
        155,
        170,
        186,
        201,
        248,
        255,
        300,
        332,
        365,
        386,
        429,
        489,
        524,
        531,
    ):
        steel(f, 0.78 if f in (155, 248, 332, 489, 524) else 0.39, (-1) ** f * 0.28)
    for start, span in [
        (145, 13),
        (175, 20),
        (277, 14),
        (303, 25),
        (356, 8),
        (380, 22),
        (461, 27),
        (511, 21),
    ]:
        for j in range(0, span, 2):
            steel(start + j, 0.15 + rng.random() * 0.14, j / span - 0.5)
    for f in (64, 211, 370):
        growl(f, 0.71)
    for f, d, p in [
        (48, 17, -0.2),
        (109, 26, 0.3),
        (135, 14, -0.55),
        (152, 23, 0.2),
        (205, 20, 0.3),
        (228, 23, -0.33),
        (265, 19, -0.5),
        (292, 24, 0.53),
        (322, 12, 0.32),
        (353, 15, -0.48),
        (378, 33, -0.3),
        (403, 19, 0.4),
        (452, 36, -0.25),
        (503, 25, 0.23),
    ]:
        swoop(f, d, 0.9, p)
    for f in (248, 332, 420):
        for j in range(24):
            bell(
                f + rng.uniform(2, 24),
                rng.uniform(590, 3012),
                rng.uniform(0.02, 0.099),
                rng.uniform(-0.7, 0.7),
            )
    for f, h in [(525, 146.83), (528, 220), (531, 293.66), (534, 440)]:
        bell(f, h, 0.29)
    for delay, volume in [(2321, 0.13), (4733, 0.08), (8307, 0.061)]:
        bus[delay:] += bus[:-delay, ::-1] * volume
    bus *= np.minimum(1, np.arange(len(bus))[::-1, None] / 23000)
    with wave.open(str(file), "wb") as wav:
        wav.setparams((2, 2, SR, 0, "NONE", ""))
        wav.writeframes((np.tanh(bus * 0.88) * 28300).astype("<i2").tobytes())
