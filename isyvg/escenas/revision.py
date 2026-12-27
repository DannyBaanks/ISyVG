"""Eyes for whoever builds: what the camera really shows of each thing.

Runs without the renderer, in about a second. It returns one row per thing
(box, visible share, neighbours) and notices with a way out. The rows are also
what a later step can compare against a screen capture: structure, not pixels.
"""

from __future__ import annotations

import numpy as np

from .escena import Problema, _chocan, malla, proyectar
from .vocabulario import LUCES

W, H = 480, 300
LEJOS = 0.09   # metres of empty table before two things stop reading as one group


def _raster(plano, verts, caras, depth, owner, number):
    q = proyectar(plano, verts, (W, H))
    tris = np.concatenate([caras[:, [0, 1, 2]], caras[:, [0, 2, 3]]])
    p = q[tris]
    if (p[:, :, 2] <= 0.01).any():
        p = p[(p[:, :, 2] > 0.01).all(1)]
    lo = np.floor(p[:, :, :2].min(1)).astype(int)
    hi = np.ceil(p[:, :, :2].max(1)).astype(int)
    area = (p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1]) - (p[:, 1, 1] - p[:, 0, 1]) * (p[:, 2, 0] - p[:, 0, 0])
    keep = (np.abs(area) > 1e-9) & (hi[:, 0] >= 0) & (hi[:, 1] >= 0) & (lo[:, 0] < W) & (lo[:, 1] < H)
    for (a, b, c), (x0, y0), (x1, y1), s in zip(p[keep], lo[keep], hi[keep], area[keep]):
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W - 1), min(y1, H - 1)
        if x1 < x0 or y1 < y0:
            continue
        x, y = np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1)[:, None] + 0.5
        u = ((b[0] - x) * (c[1] - y) - (b[1] - y) * (c[0] - x)) / s
        v = ((c[0] - x) * (a[1] - y) - (c[1] - y) * (a[0] - x)) / s
        w = 1 - u - v
        z = u * a[2] + v * b[2] + w * c[2]
        d = depth[y0:y1 + 1, x0:x1 + 1]
        hit = (u >= 0) & (v >= 0) & (w >= 0) & (z < d)
        d[hit] = z[hit]
        owner[y0:y1 + 1, x0:x1 + 1][hit] = number


def mirar(plano):
    """Owner map plus one row per thing."""
    owner = np.zeros((H, W), np.int16)
    depth = np.full((H, W), 1e9)
    filas = []
    for n, c in enumerate(plano.cosas, 1):
        parts = [p for p in malla(c) if p.papel != "flama"]
        solo, own = np.full((H, W), 1e9), np.zeros((H, W), np.int16)
        for p in parts:
            _raster(plano, p.verts, p.caras, solo, own, n)
        q = proyectar(plano, np.concatenate([p.verts for p in parts]), (W, H))
        out = np.mean((q[:, 0] < 0) | (q[:, 0] > W) | (q[:, 1] < 0) | (q[:, 1] > H))
        front = (own > 0) & (solo < depth)
        depth[front], owner[front] = solo[front], n
        filas.append({"id": c.id, "pieza": c.pieza, "material": c.material, "solo": int((own > 0).sum()), "fuera": round(float(out), 3), "z": round(float(q[:, 2].mean()), 3)})
    for n, f in enumerate(filas, 1):
        ys, xs = np.nonzero(owner == n)
        f["pixeles"] = len(xs)
        f["visible"] = round(len(xs) / max(1, f["solo"]), 3)
        f["caja"] = [int(xs.min()), int(ys.min()), int(np.ptp(xs)) + 1, int(np.ptp(ys)) + 1] if len(xs) else None
    return owner, filas


def _bordes(owner, n, halo=0):
    """Pairs of pixels across the outline of thing n: (inside, outside).

    `halo`: how many pixels its hair reaches past the shape that was measured.
    """
    mine = owner == n
    out = []
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        # Two pixels out on each side: right at the edge the lens has mixed them.
        a = mine & ~np.roll(mine, (-dy, -dx), (0, 1))
        y, x = np.nonzero(a)
        yi, xi, yo, xo = y - dy * 2, x - dx * 2, y + dy * (3 + halo), x + dx * (3 + halo)
        ok = (np.minimum(yi, yo) >= 0) & (np.minimum(xi, xo) >= 0) & (np.maximum(yi, yo) < H) & (np.maximum(xi, xo) < W)
        yi, xi, yo, xo = yi[ok], xi[ok], yo[ok], xo[ok]
        real = mine[yi, xi] & ~mine[yo, xo]
        out.append(np.stack([yi[real], xi[real], yo[real], xo[real]], 1))
    return np.concatenate(out)


def _lab(rgb):
    v = rgb.astype(float) / 255
    v = np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
    xyz = v @ np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]]) / np.array([0.9505, 1, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def _lamina(dibujo):
    """What a frame would show, when it is nothing or next to nothing."""
    from ..core import run
    st = run(dibujo).state if dibujo else None
    ink = [p for p in st.paths if p.segments] if st else []
    if not ink:
        return "SIN_DIBUJO", "está en blanco. Ponle «dibujo» o quítalo"
    side = min(st.width, st.height)
    if max(p.width for p in ink) < side * 0.01 and all(p.fill == "none" for p in ink):
        return "TRAZO_FINO", f"tiene trazos de {max(p.width for p in ink)} en un papel de {st.width} × {st.height}: casi no se ven. Usa WIDTH {max(2, round(side * 0.03))}"
    return None


def _solas(plano):
    """Things with a wide empty strip around their group: [(id, cm)], widest first.

    Walks from the biggest thing to the closest one left, again and again; each
    step longer than LEJOS is a hole in the composition.
    """
    left = sorted(plano.cosas, key=lambda c: -c.alto * np.ptp(c.casco[:, 0]))
    group, out = [left.pop(0)], []

    def gap(a, b):
        return 0.0 if _chocan(a.casco, b.casco) else float(np.linalg.norm(a.casco[:, None] - b.casco[None], axis=2).min())
    while left:
        cm, c = min(((min(gap(o, g) for g in group), o) for o in left), key=lambda t: t[0])
        left.remove(c)
        group.append(c)
        if cm > LEJOS:
            out.append((c.id, cm * 100))
    return sorted(out, key=lambda t: -t[1])


def avisos(plano, owner, filas, foto=None):
    """Notices from the geometry and, with a picture, from its real pixels."""
    out = []

    def di(codigo, f, dice, *huella):
        n = [c.id for c in plano.cosas].index(f["id"])
        out.append(Problema(codigo, f"cosas[{n}]", dice, ":".join([codigo, f["pieza"], *huella])))

    ids = [f["id"] for f in filas]
    for n, f in enumerate(filas, 1):
        if f["visible"] < (0.15 if any(o.at[2] > plano.cosas[n - 1].at[2] and abs(o.at[0] - plano.cosas[n - 1].at[0]) < 0.05 for o in plano.cosas) else 0.3):
            y, x = np.nonzero(owner)
            near = None
            c = plano.cosas[n - 1]
            q = proyectar(plano, np.array([[*c.casco.mean(0), c.at[2] + c.alto / 2]]), (W, H))[0]
            if 0 <= q[0] < W and 0 <= q[1] < H and owner[int(q[1]), int(q[0])] not in (0, n):
                near = ids[owner[int(q[1]), int(q[0])] - 1]
            di("TAPADA", f, f"De «{f['id']}» se ve {f['visible']:.0%}" + (f"; la tapa «{near}»" if near else "") + ". Muévela a un lado, ponla delante" + ("" if plano.camara in ("tres_cuartos", "cenital") else " o usa la cámara tres_cuartos"), plano.camara)
        elif f["caja"] and min(f["caja"][2:]) < 11:
            di("CHICA", f, f"«{f['id']}» mide {f['caja'][2]} × {f['caja'][3]} en una foto de {W} × {H}. Sube su alto_cm o acércate con camara detalle y foco")
        if f["fuera"] > 0.15 and not (plano.camara == "detalle" and plano.foco):
            di("FUERA", f, f"{f['fuera']:.0%} de «{f['id']}» queda fuera del cuadro. Acércala al centro")
        if f["pieza"] == "cuadro" and (say := _lamina(plano.cosas[n - 1].dibujo)):
            di(say[0], f, f"«{f['id']}» {say[1]}")
    solas = _solas(plano)
    if solas and not (plano.camara == "detalle" and plano.foco):
        names = ", ".join(f"«{k}» ({cm:.0f} cm)" for k, cm in solas[:4])
        out.append(Problema("DISPERSA", "cosas", f"Hay mucha mesa vacía y todo sale chico. Lejos de las demás: {names}. Acércalas con junto_a y separacion_cm de 1 a 5, o quítales el lugar y se acomodan solas", f"DISPERSA:{plano.camara}"))
    if foto is None:
        return out

    from PIL import Image
    small = np.asarray(Image.fromarray(foto).resize((W, H), Image.LANCZOS))
    lab = _lab(small)
    for n, f in enumerate(filas, 1):
        if f["pixeles"] < 60:
            continue
        L = lab[owner == n, 0]
        burnt = float((L > 98.5).mean())
        f["claridad"], f["quemado"] = round(float(L.mean()), 1), round(burnt, 3)
        if burnt > 0.12 and f["pieza"] != "vela":
            di("QUEMADA", f, f"{burnt:.0%} de «{f['id']}» salió blanco sin detalle. Usa un color menos claro o la luz nublado", plano.luz)
        if f["material"] == "vidrio":
            continue  # glass is meant to look like what is behind it
        hair = plano.cosas[n - 1].pelo
        e = _bordes(owner, n, round(hair.largo * 0.6 / plano.cosas[n - 1].alto * f["caja"][3]) if hair else 0)
        if len(e) < 40:
            continue
        far = np.linalg.norm(lab[e[:, 0], e[:, 1]] - lab[e[:, 2], e[:, 3]], axis=1)
        soft = float((far < 7).mean())
        f["confuso"] = round(soft, 3)
        if soft > 0.5:
            who = np.bincount(owner[e[far < 7][:, 2], e[far < 7][:, 3]], minlength=len(ids) + 1)
            k = int(who.argmax())
            di("CONFUNDIDA", f, f"{soft:.0%} de la orilla de «{f['id']}» tiene casi el color de {'«' + ids[k - 1] + '»' if k else 'el fondo'}. Cambia su color o el lugar", "fondo" if not k else filas[k - 1]["pieza"])
    mid = float(np.median(lab[..., 0]))
    if mid < (4 if plano.luz == "noche" else 18):
        out.append(Problema("OSCURA", "luz", f"La foto quedó muy oscura (claridad media {mid:.0f} de 100). Usa otra luz", f"OSCURA:{plano.luz}:{plano.lugar}"))
    warm = float(lab[..., 2].mean())
    if LUCES[plano.luz].get("calida") and warm < 2:
        out.append(Problema("LUZ_NO_LLEGA", "luz", f"La luz «{plano.luz}» debía entibiar la foto y salió fría ({warm:.0f}): algo la tapa. Es un defecto del SDK, no de tu escena", f"LUZ_NO_LLEGA:{plano.luz}:{plano.lugar}"))
    if mid > 96:
        out.append(Problema("QUEMADA", "luz", f"El fondo quedó blanco (claridad media {mid:.0f} de 100)", f"QUEMADA:{plano.luz}:{plano.lugar}"))
    return out
