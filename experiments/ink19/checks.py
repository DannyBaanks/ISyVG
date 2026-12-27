"""Vector witnesses and visibility measured on the actual composited drawing."""

from math import dist
from xml.etree.ElementTree import fromstring

import cv2
import numpy as np
from control import pen

OFFSET = pen.OFFSET

from control import MARKS, isyvg
from control import raster as r


def raw(svg):
    buf = np.zeros((720, 1280, 4), np.uint8)
    surface = r.create(buf.ctypes.data, 0, 1280, 720, 5120)
    ctx = r.context(surface)
    r.translate(ctx, -OFFSET[0], -OFFSET[1])
    handle = r.load(svg, len(svg), None)
    try:
        if not handle or not r.draw(
            handle, ctx, (r.c_double * 4)(0, 0, 8192, 8192), None
        ):
            raise ValueError("raster")
    finally:
        if handle:
            r.free(handle)
        r.destroy(ctx)
        r.finish(surface)
    return buf[:, :, :3].copy()


def plain(code):
    return raw(isyvg.run_to_svg(code))


def emitted(svg, marks):
    paths = {
        p.attrib["id"]: p
        for p in fromstring(svg).iter("{http://www.w3.org/2000/svg}path")
    }
    if set(marks) != set(MARKS) | {"contact-tooth", "contact-nail"}:
        raise ValueError("missing mark")
    for name, m in marks.items():
        x, y = paths[name].attrib["d"].split()[1:3]
        knot = (float(x) - OFFSET[0], float(y) - OFFSET[1])
        if dist(knot, m["xy"]) > 0.008 or (name in MARKS and m["local"] != MARKS[name]):
            raise ValueError(f"{name} geometry mismatch")
        m["emitted"] = knot
    names = list(paths)
    if names.index("contact-nail") >= names.index("contact-tooth"):
        raise ValueError("reversed depth")


def visible(svg, marks):
    # Counterfactual recoloring in a diagnostic copy, keeping all later occluders.
    # Roots are far enough apart to use disjoint sampling windows.
    masks = []
    for c in (b"ffffff", b"000000"):
        blob = svg
        for name in MARKS:
            start = blob.index(b'fill="#', blob.index(f'id="{name}"'.encode())) + 7
            blob = blob[:start] + c + blob[start + 6 :]
        masks.append(raw(blob))
    delta = cv2.absdiff(*masks)[:, :, 0]
    for name in MARKS:
        m = marks[name]
        x, y = map(round, m["xy"])
        if not (0 <= x < 1280 and 0 <= y < 720):
            m["visibility"] = "cropped"
            continue
        if any(dist(m["xy"], marks[n]["xy"]) < 18 for n in MARKS if n != name):
            raise ValueError("overlapping windows")
        strength = int(delta[max(y - 7, 0) : y + 8, max(x - 7, 0) : x + 8].max())
        m.update(
            contrast=strength, visibility="visible" if strength > 8 else "occluded"
        )


def diagram(im, marks, only_contact=False):
    image = im.copy()
    for idx, name in enumerate(MARKS):
        if only_contact:
            break
        m = marks[name]
        x, y = map(round, m["xy"])
        c = ((243, 223, 68), (69, 193, 255), (220, 145, 255))[idx // 4]
        if m["visibility"] != "visible":
            c = (126, 126, 126)
        for rad, col, w in ((9, (10, 10, 15), 4), (9, c, 2), (2, c, -1)):
            cv2.circle(image, (x, y), rad, col, w, cv2.LINE_AA)
        text = "FKM"[idx // 4] + str(idx % 4 + 1)
        for col, w in (((10, 10, 15), 4), (c, 1)):
            cv2.putText(
                image,
                text,
                (x + 11, y - 6),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.53,
                col,
                w,
                cv2.LINE_AA,
            )
    for key, sign, col in [
        ("contact-nail", 1, (58, 165, 255)),
        ("contact-tooth", -1, (255, 251, 75)),
    ]:
        x, y = map(round, marks[key]["xy"])
        p = (x + sign * 87, y - sign * 97)
        cv2.line(image, p, (x, y), (14, 11, 20), 5, cv2.LINE_AA)
        cv2.line(image, p, (x, y), col, 2, cv2.LINE_AA)
        cv2.ellipse(
            image,
            (x, y),
            (16, 16),
            0,
            sign * 90 - 90,
            sign * 90 + 90,
            col,
            3,
            cv2.LINE_AA,
        )
        if only_contact:
            text = "GARRA 02" if sign == 1 else "DIENTE 08"
            for c, w in (((11, 7, 19), 5), (col, 2)):
                cv2.putText(
                    image,
                    text,
                    (p[0] - 65, p[1] - 6),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.76,
                    c,
                    w,
                    cv2.LINE_AA,
                )
    return image
