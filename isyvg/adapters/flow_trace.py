"""EXPERIMENT (separate, reversible): FLOW ExecutionTrace -> .isyvg program.

Reads only the trace JSON written by `flow run --trace` (schema
`flow-0.1+trace-1`). It never imports or runs the FLOW VM and does not
interpret FLOW's ISA: it only turns PARTICLE_SPAWN / PARTICLE_MOVE events
into pen strokes, one path per particle (`particle-<pid>`).

Points outside the canvas (a particle leaving the field) lift the pen; the
next in-bounds move starts a new auto-ID path. Remove this module and the
`flow-trace` subcommand to undo the experiment.

Fail-closed: a malformed trace raises ValueError and nothing is emitted.
Every value that reaches the program text is validated first, and the
finished program is run through the core before it is returned.
"""

from __future__ import annotations

import colorsys
import math
import re
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation

from ..core import MAX_DIM, NUM_RE, Q, Deny, fmt, run

SUPPORTED = ("flow-0.1+trace-1",)
_SHA_RE = re.compile(r"^[0-9a-fA-F]{1,128}$")
_SEED_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_MAX_COORD = 1e6


def _bad(detail: str) -> ValueError:
    return ValueError(f"bad FLOW trace: {detail}")


def _int(v, what: str, lo: int, hi: int) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise _bad(f"{what} must be an integer in {lo}..{hi}, got {v!r}")
    return v


def _coord(v, what: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise _bad(f"{what} must be a number, got {v!r}")
    try:
        f = float(v)
    except OverflowError:
        raise _bad(f"{what} is too large: {v!r}") from None
    if not math.isfinite(f) or abs(f) > _MAX_COORD:
        raise _bad(f"{what} must be finite, got {v!r}")
    return f


def pid_hex(pid: int) -> str:
    """Deterministic distinct colour per particle (golden-angle hue)."""
    _int(pid, "pid", 0, 10**9)
    h = (pid * 0.618033988749895) % 1.0
    r, g, b = colorsys.hsv_to_rgb(h, 0.75, 0.85)
    return "#{:02x}{:02x}{:02x}".format(round(r * 255), round(g * 255), round(b * 255))


def _q(v: float, scale: int) -> Decimal:
    try:
        return (Decimal(repr(float(v))) * scale).quantize(Q, rounding=ROUND_HALF_EVEN)
    except (InvalidOperation, ValueError, OverflowError):
        raise _bad(f"coordinate too large: {v!r}") from None


def _width_text(width, w: int, h: int) -> str:
    if isinstance(width, bool) or not isinstance(width, (int, float, str)):
        raise _bad(f"width must be a number, got {width!r}")
    if isinstance(width, str) and not NUM_RE.match(width):
        raise _bad(f"width must be a number, got {width!r}")
    try:
        d = Decimal(repr(width)) if not isinstance(width, str) else Decimal(width)
        d = d.quantize(Q, rounding=ROUND_HALF_EVEN)
    except (InvalidOperation, ValueError, OverflowError):
        raise _bad(f"width must be a number, got {width!r}") from None
    if not 0 < d <= min(w, h):
        raise _bad(f"width must be > 0 and <= {min(w, h)}, got {width!r}")
    return fmt(d)


def trace_to_isyvg(trace: dict, scale: int = 8, width: str = "1.5") -> str:
    if not isinstance(trace, dict):
        raise _bad("trace must be an object")
    meta = trace.get("metadata")
    if not isinstance(meta, dict):
        raise _bad("metadata must be an object")
    if meta.get("engine") != "FLOW":
        raise ValueError("not a FLOW trace (metadata.engine != 'FLOW')")
    if meta.get("engine_version") not in SUPPORTED:
        raise ValueError(f"unsupported trace version {meta.get('engine_version')!r}")
    scale = _int(scale, "scale", 1, MAX_DIM)
    seed = meta.get("seed")
    if seed is not None and not (isinstance(seed, int) and not isinstance(seed, bool)
                                 or isinstance(seed, str) and _SEED_RE.match(seed)):
        raise _bad(f"seed must be an integer or a plain name, got {seed!r}")
    sha = meta.get("program_sha256")
    if sha is not None and not (isinstance(sha, str) and _SHA_RE.match(sha)):
        raise _bad(f"program_sha256 must be hex, got {sha!r}")
    config = meta.get("config")
    if not isinstance(config, dict):
        raise _bad("metadata.config must be an object")
    size = config.get("image_size")
    if not isinstance(size, (list, tuple)) or len(size) != 2:
        raise _bad(f"image_size must be [w, h], got {size!r}")
    iw = _int(size[0], "image_size[0]", 1, MAX_DIM)
    ih = _int(size[1], "image_size[1]", 1, MAX_DIM)
    W, H = iw * scale, ih * scale
    if W > MAX_DIM or H > MAX_DIM:
        raise _bad(f"canvas {W}x{H} exceeds {MAX_DIM}")
    width_text = _width_text(width, W, H)

    events = trace.get("events", [])
    if not isinstance(events, list):
        raise _bad("events must be a list")
    spawns: dict[int, tuple[float, float]] = {}
    moves: dict[int, list[tuple[float, float, float]]] = {}
    for ev in events:
        if not isinstance(ev, dict) or not isinstance(ev.get("type"), str):
            raise _bad(f"event must be an object with a type, got {ev!r}")
        t = ev["type"]
        if t not in ("PARTICLE_SPAWN", "PARTICLE_MOVE"):
            continue
        pid = _int(ev.get("pid"), "pid", 0, 10**9)
        p = ev.get("payload")
        if not isinstance(p, dict):
            raise _bad(f"{t} payload must be an object")
        if t == "PARTICLE_SPAWN":
            if pid in spawns:
                raise _bad(f"duplicate spawn for pid {pid}")
            spawns[pid] = (_coord(p.get("x"), "spawn x"), _coord(p.get("y"), "spawn y"))
        else:
            tick = _coord(ev.get("tick"), "tick")
            moves.setdefault(pid, []).append(
                (tick, _coord(p.get("x_to"), "move x_to"), _coord(p.get("y_to"), "move y_to")))
    orphans = sorted(set(moves) - set(spawns))
    if orphans:
        raise _bad(f"moves for particles that never spawned: {orphans}")

    def inside(x: Decimal, y: Decimal) -> bool:
        return 0 <= x <= W and 0 <= y <= H

    lines = [
        "# ISyVG from FLOW ExecutionTrace (experiment flow_trace)",
        f"# engine_version={meta.get('engine_version')} seed={seed}",
        f"# program_sha256={sha}",
        f"# image_size={iw}x{ih} scale={scale} particles={len(spawns)}",
        f"CANVAS {W} {H} #0b0d12",
        f"WIDTH {width_text}",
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
        if not cur:
            skipped += 1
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
    text = "\n".join(lines) + "\n"
    try:
        run(text)  # the adapter only ever returns a program the core accepts
    except Deny as e:
        raise _bad(f"trace does not convert to a valid program: {e}") from None
    return text
