"""M2: painted-style background for the anime shot (static, deterministic).

- sky: smooth vertical gradient (many interpolated bands, not 4 flat ones)
- sun: core + soft halo rings with alpha (svg fill-opacity)
- mountains: far/near ranges with shadow faces on the side away from the sun
- depth haze: translucent sky-coloured veils between layers (atmospheric perspective)
- texture: seeded grass tufts on the hill and stipple on the near range

Everything is built from a fixed seed: same code, same bytes. All points are
clamped to the canvas because the core fails closed on OUT_OF_CANVAS.
"""

from __future__ import annotations

import math
import random

from isyvg.scene import Symbol, ellipse_shape, polyline_shape

W, H = 960, 540
SKY_STOPS = [(0, "#6f9fe6"), (150, "#a9c8f5"), (260, "#d6e6ff"), (330, "#ffe0ea"),
             (400, "#ffe9c9"), (H, "#fff3d6")]
SKY_BANDS = 48
SUN = (760.0, 150.0)
SEED = 20261211
# soft veils: (name, y_top, y_bottom, rgb, alpha_top, alpha_bottom, bands)
HAZES = [("niebla_lejos", 190, 420, "dbe8ff", 0x00, 0x70, 12),
         ("niebla_baja", 360, 472, "ffeadd", 0x00, 0x48, 8)]


def _hex(c: str) -> tuple[int, int, int]:
    return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)


def _mix(a: str, b: str, u: float) -> str:
    ra, ga, ba = _hex(a)
    rb, gb, bb = _hex(b)
    return "#{:02x}{:02x}{:02x}".format(round(ra + (rb - ra) * u), round(ga + (gb - ga) * u),
                                        round(ba + (bb - ba) * u))


def _sky_color(y: float) -> str:
    for (y0, c0), (y1, c1) in zip(SKY_STOPS, SKY_STOPS[1:]):
        if y0 <= y <= y1:
            return _mix(c0, c1, (y - y0) / (y1 - y0))
    return SKY_STOPS[-1][1]


def _clamp(p):
    return (min(max(p[0], 0.0), float(W)), min(max(p[1], 0.0), float(H)))


def palette() -> dict[str, str]:
    """Extra palette entries this module needs (merged into the shot palette)."""
    pal = {f"sky{i:02d}": _sky_color((i + 0.5) * H / SKY_BANDS) for i in range(SKY_BANDS)}
    pal.update({
        "halo1": "#fff8de66", "halo2": "#fff6d83d", "halo3": "#fff4d020",
        "sun_core": "#fff8dc",
        "mtn_far": "#9db3e3", "mtn_far_sh": "#8aa0d4",
        "mtn_near": "#6f86c4", "mtn_near_sh": "#5a6fae", "stipple": "#4f63a0",

        "hill": "#7dbb70", "hill_sh": "#5f9a5c", "tuft": "#4f8a4e", "tuft_hi": "#a6d98f",
        "cloud": "#ffffff", "cloud_sh": "#dcd2f2", "cloud_rim": "#fff6e8",
    })
    for name, _, _, rgb, a0, a1, n in HAZES:
        for i in range(n):
            a = round(a0 + (a1 - a0) * i / (n - 1))
            pal[f"{name}{i:02d}"] = f"#{rgb}{a:02x}"
    return pal


def sky_symbol() -> Symbol:
    step = H / SKY_BANDS
    shapes = []
    for i in range(SKY_BANDS):
        y0, y1 = i * step, min((i + 1) * step + 0.5, float(H))  # 0.5 overlap hides seams
        shapes.append(polyline_shape(f"s{i:02d}", [(0, y0), (W, y0), (W, y1), (0, y1)],
                                     stroke="clear", width=0.5, fill=f"sky{i:02d}"))
    return Symbol("cielo", shapes)


def sun_symbol() -> Symbol:
    """Halo rings are translucent; they stack into a soft glow."""
    return Symbol("sol", [
        ellipse_shape("h3", 0, 0, 130, 130, stroke="clear", width=0.5, fill="halo3"),
        ellipse_shape("h2", 0, 0, 96, 96, stroke="clear", width=0.5, fill="halo2"),
        ellipse_shape("h1", 0, 0, 66, 66, stroke="clear", width=0.5, fill="halo1"),
        ellipse_shape("sol", 0, 0, 40, 40, stroke="clear", width=0.5, fill="sun_core"),
    ])


def cloud_symbol(name: str) -> Symbol:
    """Cumulus: lit body, curved lavender underside, warm rim on the sun side."""
    return Symbol(name, [
        ellipse_shape("c", 0, 0, 80, 22, stroke="ink", width=1.4, fill="cloud"),
        ellipse_shape("c2", 26, -14, 46, 24, stroke="ink", width=1.4, fill="cloud"),
        ellipse_shape("c3", -34, -6, 34, 16, stroke="ink", width=1.4, fill="cloud"),
        polyline_shape("sh", [(-70, 8), (-40, 14), (0, 18), (40, 14), (70, 8), (40, 18),
                              (0, 21), (-40, 18)], stroke="clear", width=0.5, fill="cloud_sh"),
        ellipse_shape("rim", 46, -20, 16, 6, stroke="clear", width=0.5, fill="cloud_rim"),
    ])


def _ridge(seed: int, base: float, amp: float, step: float) -> list[tuple[float, float]]:
    rng = random.Random(seed)
    pts, x = [], 0.0
    while x < W:
        y = base - amp * (0.5 + 0.5 * math.sin(x * 0.011 + seed)) - amp * 0.4 * rng.random()
        pts.append(_clamp((x, y)))
        x += step + step * 0.6 * rng.random()
    pts.append(_clamp((float(W), pts[-1][1])))
    return pts


def _shadow_faces(ridge, fill: str, prefix: str, depth: float) -> list:
    """For each peak, shade the slope facing away from the sun (sun is to the right,
    so the LEFT slope of each peak is in shadow)."""
    faces = []
    for i in range(1, len(ridge) - 1):
        (x0, y0), (x1, y1), (x2, y2) = ridge[i - 1], ridge[i], ridge[i + 1]
        if y1 < y0 and y1 < y2:  # a peak
            foot = _clamp((x1 - (x1 - x0) * 0.35, y1 + depth))
            faces.append(polyline_shape(f"{prefix}{i}", [(x0, y0), (x1, y1), foot,
                                                         _clamp((x0, y0 + depth * 0.6))],
                                        stroke="clear", width=0.5, fill=fill))
    return faces


def range_symbol(name: str, fill: str, shade: str, base: float, amp: float, seed: int,
                 stipple: int = 0) -> Symbol:
    ridge = _ridge(seed, base, amp, 60.0)
    body = polyline_shape("m", ridge + [(float(W), float(H)), (0.0, float(H))],
                          stroke="ink", width=1.2, fill=fill)
    shapes = [body] + _shadow_faces(ridge, shade, "sh", 60.0)
    rng = random.Random(seed * 7 + SEED)
    for k in range(stipple):  # seeded texture dots under the ridge line
        x = rng.uniform(10, W - 10)
        top = min(p[1] for p in ridge if abs(p[0] - x) < 70) if any(
            abs(p[0] - x) < 70 for p in ridge) else base
        y = rng.uniform(top + 18, min(top + 120, H - 10))
        r = 1.0 + 1.2 * rng.random()
        shapes.append(ellipse_shape(f"d{k}", x, y, r, r * 0.7, stroke="clear", width=0.5,
                                    fill="stipple"))
    return Symbol(name, shapes)


def haze_symbol(name: str) -> Symbol:
    """Alpha ramp in thin bands: no hard top edge, thicker toward the bottom."""
    _, y0, y1, _, _, _, n = next(h for h in HAZES if h[0] == name)
    step = (y1 - y0) / n
    return Symbol(name, [polyline_shape(f"hz{i:02d}", [(0, y0 + i * step), (W, y0 + i * step),
                                                       (W, y0 + (i + 1) * step),
                                                       (0, y0 + (i + 1) * step)],
                                        stroke="clear", width=0.5, fill=f"{name}{i:02d}")
                         for i in range(n)])


def hill_symbol(tufts: int = 70) -> Symbol:
    pts = [(0, 470), (200, 455), (480, 468), (760, 452), (W, 470), (W, H), (0, H)]
    shapes = [polyline_shape("h", pts, stroke="ink", width=1.4, fill="hill"),
              polyline_shape("hs", [(0, 500), (300, 492), (620, 505), (W, 496), (W, H),
                                    (0, H)], stroke="clear", width=0.5, fill="hill_sh")]
    rng = random.Random(SEED)
    for k in range(tufts):  # grass tufts: three blades, light tip on the sun side
        x = rng.uniform(12, W - 12)
        y = rng.uniform(480, H - 8)
        h = 5 + 6 * rng.random()
        blades = [(x - 4, y), (x - 2, y - h * 0.8), (x, y - 1), (x + 1, y - h), (x + 2, y - 1),
                  (x + 5, y - h * 0.7), (x + 4, y)]
        shapes.append(polyline_shape(f"t{k}", [_clamp(p) for p in blades], stroke="clear",
                                     width=0.5, fill="tuft" if k % 3 else "tuft_hi"))
    return Symbol("colina", shapes)


def background_symbols() -> list[Symbol]:
    return [sky_symbol(), sun_symbol(), cloud_symbol("nube"),
            range_symbol("sierra_lejos", "mtn_far", "mtn_far_sh", 330, 90, 3),
            haze_symbol("niebla_lejos"),
            range_symbol("sierra_cerca", "mtn_near", "mtn_near_sh", 380, 70, 9, stipple=90),
            haze_symbol("niebla_baja"),
            hill_symbol()]
