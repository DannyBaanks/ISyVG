import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ctypes import CDLL, c_char_p, c_double, c_int, c_size_t, c_void_p

import isyvg

from pen import OFFSET


def bind(lib, name, ret, *args):
    func = getattr(CDLL(lib), name)
    func.restype, func.argtypes = ret, args
    return func


ptr = c_void_p
create = bind(
    "libcairo.so.2",
    "cairo_image_surface_create_for_data",
    ptr,
    ptr,
    c_int,
    c_int,
    c_int,
    c_int,
)
context = bind("libcairo.so.2", "cairo_create", ptr, ptr)
translate = bind("libcairo.so.2", "cairo_translate", None, ptr, c_double, c_double)
destroy = bind("libcairo.so.2", "cairo_destroy", None, ptr)
finish = bind("libcairo.so.2", "cairo_surface_destroy", None, ptr)
load = bind("librsvg-2.so.2", "rsvg_handle_new_from_data", ptr, c_char_p, c_size_t, ptr)
draw = bind("librsvg-2.so.2", "rsvg_handle_render_document", c_int, ptr, ptr, ptr, ptr)
free = bind("libgobject-2.0.so.0", "g_object_unref", None, ptr)
import cv2
import numpy as np

cv2.setNumThreads(1)
y, x = np.ogrid[-1:1:720j, -1:1:1280j]
shade = (1.02 - 0.16 * (x * x + y * y) ** 1.5).astype(np.float32)[:, :, None]


def paint(program, f):
    svg = isyvg.run_to_svg(program)
    raw = np.zeros((720, 1280, 4), np.uint8)
    surface = create(raw.ctypes.data, 0, 1280, 720, 5120)
    ctx = context(surface)
    translate(ctx, -OFFSET[0], -OFFSET[1])
    handle = load(svg, len(svg), None)
    try:
        if not handle or not draw(handle, ctx, (c_double * 4)(0, 0, 8192, 8192), None):
            raise ValueError("librsvg render failed")
    finally:
        if handle:
            free(handle)
        destroy(ctx)
        finish(surface)
    rgb = raw[:, :, :3].copy()
    small = cv2.resize(rgb, (320, 180), interpolation=cv2.INTER_AREA)
    hot = cv2.subtract(small, (135, 135, 135, 0))
    blur = cv2.addWeighted(
        cv2.GaussianBlur(hot, (11, 11), 2.5),
        0.67,
        cv2.GaussianBlur(hot, (43, 43), 11),
        0.47,
        0,
    )
    bloom = cv2.resize(blur, (1280, 720))
    noise = np.random.default_rng(137 + f).integers(
        -3, 4, size=(720, 1280, 1), dtype=np.int16
    )
    return svg, np.clip(
        (rgb.astype(np.float32) + bloom) * shade + noise, 0, 255
    ).astype(np.uint8)
