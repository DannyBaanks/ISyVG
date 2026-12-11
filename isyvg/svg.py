"""Deterministic SVG renderer for an ISyVG State.

Fixed element and attribute order, fixed number formatting (fmt), no
timestamps, no randomness: the same State always gives the same bytes.
"""

from __future__ import annotations

from .core import Path, State, fmt


def _paint(hex_color: str) -> tuple[str, str | None]:
    """'#rrggbb[aa]' -> ('#rrggbb', opacity or None when opaque)."""
    if hex_color == "none":
        return "none", None
    rgb, alpha = hex_color[:7], hex_color[7:]
    if not alpha or alpha == "ff":
        return rgb, None
    op = int(alpha, 16) / 255
    s = f"{op:.3f}".rstrip("0").rstrip(".")
    return rgb, s or "0"


def path_d(p: Path) -> str:
    parts = [f"M {fmt(p.start[0])} {fmt(p.start[1])}"]
    for cmd, vals in p.segments:
        parts.append(cmd + " " + " ".join(fmt(v) for v in vals))
    if p.closed:
        parts.append("Z")
    return " ".join(parts)


def _path_el(p: Path) -> str:
    attrs = [("id", p.id), ("d", path_d(p))]
    fill, fill_op = _paint(p.fill)
    attrs.append(("fill", fill))
    if fill_op is not None:
        attrs.append(("fill-opacity", fill_op))
    stroke, stroke_op = _paint(p.stroke)
    attrs.append(("stroke", stroke))
    if stroke_op is not None:
        attrs.append(("stroke-opacity", stroke_op))
    attrs += [
        ("stroke-width", fmt(p.width)),
        ("stroke-linecap", p.cap),
        ("stroke-linejoin", p.join),
    ]
    return "<path " + " ".join(f'{k}="{v}"' for k, v in attrs) + "/>"


def render_svg(st: State) -> bytes:
    w, h = st.width, st.height
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
    ]
    if st.background:
        bg, bg_op = _paint(st.background)
        extra = f' fill-opacity="{bg_op}"' if bg_op is not None else ""
        out.append(f'<rect id="background" x="0" y="0" width="{w}" height="{h}" fill="{bg}"{extra}/>')
    for layer in st.layers:
        paths = [p for p in st.paths if p.layer == layer]
        if not paths:
            out.append(f'<g id="layer-{layer}"/>')
            continue
        out.append(f'<g id="layer-{layer}">')
        out += [_path_el(p) for p in paths]
        out.append("</g>")
    out.append("</svg>")
    return ("\n".join(out) + "\n").encode("utf-8")
