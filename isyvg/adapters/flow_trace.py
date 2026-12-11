"""EXPERIMENT (separate, reversible): FLOW ExecutionTrace -> .isyvg program.

Reads only the trace JSON written by `flow run --trace` (schema
`flow-0.1+trace-1`). It never imports or runs the FLOW VM and does not
interpret FLOW's ISA: it only turns PARTICLE_SPAWN / PARTICLE_MOVE events
into pen strokes, one path per particle (`particle-<pid>`).

Points outside the canvas (a particle leaving the field) lift the pen; the
next in-bounds move starts a new auto-ID path. Remove this module and the
`flow-trace` subcommand to undo the experiment.
"""

from __future__ import annotations

import colorsys
from decimal import ROUND_HALF_EVEN, Decimal

from ..core import Q, fmt

SUPPORTED = ("flow-0.1+trace-1",)


def pid_hex(pid: int) -> str:
    """Deterministic distinct colour per particle (golden-angle hue)."""
    h = (pid * 0.618033988749895) % 1.0
    r, g, b = colorsys.hsv_to_rgb(h, 0.75, 0.85)
    return "#{:02x}{:02x}{:02x}".format(round(r * 255), round(g * 255), round(b * 255))


def _q(v: float, scale: int) -> Decimal:
    return (Decimal(repr(float(v))) * scale).quantize(Q, rounding=ROUND_HALF_EVEN)


def trace_to_isyvg(trace: dict, scale: int = 8, width: str = "1.5") -> str:
    meta = trace.get("metadata") or {}
    if meta.get("engine") != "FLOW":
        raise ValueError("not a FLOW trace (metadata.engine != 'FLOW')")
    if meta.get("engine_version") not in SUPPORTED:
        raise ValueError(f"unsupported trace version {meta.get('engine_version')!r}")
    if not isinstance(scale, int) or scale < 1:
        raise ValueError("scale must be an integer >= 1")
    iw, ih = meta["config"]["image_size"]
    W, H = iw * scale, ih * scale

    spawns: dict[int, tuple[float, float]] = {}
    moves: dict[int, list[tuple[int, float, float]]] = {}
    for ev in trace.get("events", []):
        t, pid, p = ev["type"], ev["pid"], ev.get("payload", {})
        if t == "PARTICLE_SPAWN":
            spawns[pid] = (p["x"], p["y"])
        elif t == "PARTICLE_MOVE":
            moves.setdefault(pid, []).append((ev["tick"], p["x_to"], p["y_to"]))

    def inside(x: Decimal, y: Decimal) -> bool:
        return 0 <= x <= W and 0 <= y <= H

    lines = [
        "# ISyVG from FLOW ExecutionTrace (experiment flow_trace)",
        f"# engine_version={meta.get('engine_version')} seed={meta.get('seed')}",
        f"# program_sha256={meta.get('program_sha256')}",
        f"# image_size={iw}x{ih} scale={scale} particles={len(spawns)}",
        f"CANVAS {W} {H} #0b0d12",
        f"WIDTH {width}",
        "CAP round",
        "JOIN round",
    ]
    skipped = 0
    for pid in sorted(spawns):
        sx, sy = _q(spawns[pid][0], scale), _q(spawns[pid][1], scale)
        steps = [(_q(x, scale), _q(y, scale)) for _t, x, y in sorted(moves.get(pid, []), key=lambda m: m[0])]
        # split into runs of in-bounds points, starting at the spawn
        runs: list[list[tuple[Decimal, Decimal]]] = []
        cur: list[tuple[Decimal, Decimal]] = [(sx, sy)] if inside(sx, sy) else []
        for pt in steps:
            if inside(*pt):
                cur.append(pt)
            else:
                skipped += 1
                if len(cur) > 1:
                    runs.append(cur)
                cur = []
        if len(cur) > 1:
            runs.append(cur)
        if not runs:
            continue
        lines.append(f"COLOR particle_{pid} {pid_hex(pid)}")
        for i, run_pts in enumerate(runs):
            lines.append("PEN up")
            lines.append(f"MOVE {fmt(run_pts[0][0])} {fmt(run_pts[0][1])}")
            if i == 0:
                lines.append(f"ID particle-{pid}")
            for x, y in run_pts[1:]:
                lines.append(f"LINE {fmt(x)} {fmt(y)}")
    lines.append("PEN up")
    lines.append(f"# out_of_canvas_points_skipped={skipped}")
    return "\n".join(lines) + "\n"
