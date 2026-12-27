"""Offline registration sheet. Raster references never enter the ISyVG interpreter."""
from __future__ import annotations

import base64
import io
import json
import math
from importlib.resources import files
from typing import Sequence

from .core import MAX_DIM, MAX_OPS, fmt, parse_program, run

MAX_FRAMES = 240


def _image(data: bytes):
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise ValueError("install isyvg[lightbox] for the reference sheet") from exc
    try:
        with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as src:
            if max(src.size) > MAX_DIM or src.width * src.height > 16777216:
                raise ValueError("reference too large")
            rgba = ImageOps.exif_transpose(src).convert("RGBA")
            page = Image.new("RGB", rgba.size, "white")
            page.paste(rgba, mask=rgba.getchannel("A"))
            return page
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError("unreadable reference (PNG, JPEG or WebP)") from exc


def trace_ink(data: bytes, *, threshold: int = 138, tolerance: float = .65,
              min_area: float = 2, budget: int = 14500) -> str:
    """Trace nested black/white regions at pixel centres, in document coordinates.

    White counterforms are painted explicitly on white paper. Refuse complex
    panels instead of silently dropping lines or exceeding the operation limit.
    """
    if not (0 <= threshold <= 255 and 0 <= tolerance <= MAX_DIM
            and math.isfinite(min_area) and min_area >= 0 and 1 <= budget <= MAX_OPS):
        raise ValueError("invalid trace parameters")
    try:
        import cv2
        import numpy as np
    except ImportError as exc:
        raise ValueError("install isyvg[lightbox] to trace contours") from exc
    image = _image(data)
    w, h = image.size
    mask = np.asarray(image.convert("L")) <= threshold
    # Supersample the mask to keep a one-pixel hair from collapsing into a line.
    mask = np.repeat(np.repeat(mask.view(np.uint8), 2, 0), 2, 1)
    contours, tree = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    ops = [f"CANVAS {w} {h} #ffffff", "LAYER Calca", "COLOR #00000000"]
    depths = []
    fill = None
    for index, path in enumerate(contours):
        parent = int(tree[0, index, 3])
        depth = 0 if parent == -1 else depths[parent] + 1
        depths.append(depth)
        if cv2.contourArea(path) < min_area * 4:
            continue
        points = cv2.approxPolyDP(path, 2 * tolerance, True).reshape(-1, 2)
        if len(points) < 3:
            x, y, dx, dy = cv2.boundingRect(path)
            if min(dx, dy) <= 2:
                points = [(x, y), (x+dx-1, y), (x+dx-1, y+dy-1), (x, y+dy-1)]
            else:
                points = cv2.approxPolyDP(path, .75, True).reshape(-1, 2)
        color = "#ffffff" if depth % 2 else "#000000"
        if color != fill:
            ops.append("FILL " + color)
            fill = color
        if len(ops) + len(points) + 1 > budget:
            raise ValueError("trace over budget; crop the panel or increase tolerance/min_area")
        for j, (x, y) in enumerate(points):
            ops.append(f"{'LINE' if j else 'MOVE'} {x*.5+.25} {y*.5+.25}")
        ops.append("CLOSE")
    if len(ops) > budget:
        raise ValueError("trace over budget")
    source = "\n".join(ops) + "\n"
    run(source)
    return source


def _frame(source: str, size: tuple[int, int]) -> dict:
    state = run(source).state
    if (state.width, state.height) != size:
        raise ValueError("frame and reference sizes differ")
    # Only validated instructions leave the adapter. In particular there
    # are no embedded filenames, comments or SAVE directives in the sheet.
    ops = [" ".join((op.name, *op.args)) for op in parse_program(source)
           if op.name != "SAVE"]
    paths = []
    for layer in state.layers:
        for p in state.paths:
            if p.layer == layer:
                paths.append([p.layer, p.stroke, fmt(p.width), p.fill, p.cap, p.join,
                              list(map(fmt, p.start)),
                              [[op, *map(fmt, values)] for op, values in p.segments], p.closed])
    name = "Tinta"
    while name in state.layers:
        name += "_"
        if len(name) > 64:
            raise ValueError("no pen layer available")
    return dict(ops=ops, paths=paths, paper=state.background, pen=name)


def _encode(image) -> str:
    with io.BytesIO() as f:
        image.save(f, format="PNG")
        return base64.b64encode(f.getvalue()).decode("ascii")


def lightbox(reference: bytes, programs: Sequence[str] = (), *,
             end: bytes | None = None, frames: int = 1,
             fps: int = 12, initial: int = 0) -> bytes:
    """Build one self-contained sheet. Without programs, start on blank paper."""
    if not 1 <= fps <= 60 or not 1 <= frames <= MAX_FRAMES:
        raise ValueError("fps must be 1..60 and frames 1..240")
    if len(programs) > MAX_FRAMES or (len(programs) > 1 and frames != 1):
        raise ValueError("use either a sequence of frames or one repeated frame")
    count = len(programs) if len(programs) > 1 else frames
    if not 0 <= initial < count:
        raise ValueError("initial frame outside sequence")
    image = _image(reference)
    w, h = image.size
    last = _image(end) if end is not None else None
    if last is not None and last.size != image.size:
        raise ValueError("guide A and B sizes differ")
    sources = programs or [f"CANVAS {w} {h} #ffffff"]
    data = dict(width=w, height=h, guide=_encode(image), fps=fps, limit=MAX_OPS,
                end=_encode(last) if last is not None else None,
                frame=initial, sequence=list(range(len(sources))) * frames,
                bases=[_frame(source, (w, h)) for source in sources])
    template = files("isyvg").joinpath("lightbox.html").read_text(encoding="utf-8")
    payload = json.dumps(data, separators=(",", ":")).replace("<", r"\u003c")
    return template.replace("__SHEET__", payload).encode("utf-8")
