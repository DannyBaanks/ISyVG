"""ISyVG core: deterministic vector pen, text program -> document state.

A program is text, one operation per line. The model knows the canvas size
(CANVAS w h) and drives an explicit pen: cursor, pen up/down, straight
segments, quadratic and cubic Bezier curves, stroke colour/width, layers,
path IDs, UNDO/REDO. The SVG renderer lives in svg.py.

Contract inherited from FLOW's `flow/paint/painter.py`:
- DENY, fail-closed: any fault (out of canvas, bad number, unknown op,
  wrong arity, duplicate ID, empty UNDO, drawing before CANVAS, ...) aborts
  the WHOLE program and nothing is emitted. The caller gets a Deny.
- Deterministic: numbers are decimals rounded to 0.001 (ROUND_HALF_EVEN),
  no randomness, no clock. Same program => same document => same bytes.
- Traceable: every applied operation is recorded in Result.trace.
- Pure: text in, Result out. The caller decides about files.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation

MIN_DIM = 1
MAX_DIM = 8192
MAX_OPS = 20000
MAX_LINE = 4096
Q = Decimal("0.001")

NUM_RE = re.compile(r"^-?\d+(\.\d+)?$")
NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]{0,63}$")
HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
RESERVED_ID_RE = re.compile(r"^(p\d+|layer-.*)$")
# SAVE names a plain file next to the program: no folders, no dotfiles, no ..
SAVE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*(\.[A-Za-z0-9_-]+)*\.svg$", re.IGNORECASE)
COMMENT_RE = re.compile(r"(^|\s)#(\s.*)?$")

CAPS = ("butt", "round", "square")
JOINS = ("miter", "round", "bevel")
DEFAULT_LAYER = "base"

# op -> allowed arities (number of argument tokens)
ARITY = {
    "CANVAS": (2, 3),
    "COLOR": (1, 2),
    "WIDTH": (1,),
    "FILL": (1,),
    "CAP": (1,),
    "JOIN": (1,),
    "LAYER": (1,),
    "PEN": (1,),
    "MOVE": (2,),
    "LINE": (2,),
    "QUAD": (4,),
    "CURVE": (6,),
    "CLOSE": (0,),
    "ID": (1,),
    "UNDO": (0, 1),
    "REDO": (0, 1),
    "SAVE": (1,),
}
NOT_UNDOABLE = ("CANVAS", "UNDO", "REDO", "SAVE")


class Deny(Exception):
    """Fail-closed rejection. str() == 'DENY <CODE> line <n>: <detail>'."""

    def __init__(self, code: str, line: int, detail: str = ""):
        self.code = code
        self.line = line
        self.detail = detail
        super().__init__(f"DENY {code} line {line}: {detail}".rstrip(": "))


@dataclass(frozen=True)
class Op:
    name: str
    args: tuple[str, ...]
    line: int


@dataclass
class Path:
    id: str
    user_id: bool
    layer: str
    stroke: str
    width: Decimal
    fill: str
    cap: str
    join: str
    start: tuple[Decimal, Decimal]
    segments: list[tuple[str, tuple[Decimal, ...]]] = field(default_factory=list)
    closed: bool = False


@dataclass
class State:
    width: int
    height: int
    background: str | None
    colors: dict[str, str] = field(default_factory=dict)
    stroke: str = "#000000"
    stroke_width: Decimal = Decimal(1)
    fill: str = "none"
    cap: str = "round"
    join: str = "round"
    layer: str = DEFAULT_LAYER
    layers: list[str] = field(default_factory=lambda: [DEFAULT_LAYER])
    cursor: tuple[Decimal, Decimal] = (Decimal(0), Decimal(0))
    pen: str = "up"
    paths: list[Path] = field(default_factory=list)
    current: Path | None = None
    pending_id: str | None = None
    ids: set[str] = field(default_factory=set)


@dataclass
class Result:
    state: State
    trace: list[dict]
    save: str | None


# ---------------------------------------------------------------- parsing


def strip_comment(line: str) -> str:
    """'#' at line start, or ' # ' after an op, starts a comment.
    '#rrggbb' colour arguments are never comments."""
    s = line.strip()
    if s.startswith("#"):  # no op starts with '#': whole-line comment
        return ""
    return COMMENT_RE.sub("", s).strip()


def parse_program(source: str) -> list[Op]:
    """Text -> [Op]. Checks op names, arity and line size; not semantics."""
    ops: list[Op] = []
    for n, raw in enumerate(source.splitlines(), start=1):
        if len(raw) > MAX_LINE:
            raise Deny("LINE_TOO_LONG", n, f"{len(raw)} > {MAX_LINE} chars")
        line = strip_comment(raw)
        if not line:
            continue
        toks = line.split()
        name = toks[0].upper()
        if name not in ARITY:
            raise Deny("UNKNOWN_OP", n, toks[0])
        args = tuple(toks[1:])
        if len(args) not in ARITY[name]:
            want = "|".join(str(a) for a in ARITY[name])
            raise Deny("BAD_ARITY", n, f"{name} takes {want} args, got {len(args)}")
        ops.append(Op(name, args, n))
        if len(ops) > MAX_OPS:
            raise Deny("TOO_MANY_OPS", n, f"> {MAX_OPS}")
    return ops


def num(tok: str, line: int) -> Decimal:
    if not isinstance(tok, str) or not NUM_RE.match(tok):
        raise Deny("BAD_NUMBER", line, repr(tok))
    try:
        return Decimal(tok).quantize(Q, rounding=ROUND_HALF_EVEN)
    except InvalidOperation:  # more digits than the decimal context holds
        raise Deny("BAD_NUMBER", line, f"number too large: {tok[:24]}...") from None


def _ascii_int(tok) -> int | None:
    # str.isdigit() also accepts '\u00b2' and friends, which int() rejects.
    if not isinstance(tok, str) or not tok.isascii() or not tok.isdigit():
        return None
    digits = tok.lstrip("0") or "0"
    return int(digits) if len(digits) <= 9 else 10**9  # any huge count fails its range check


def count(tok: str, line: int) -> int:
    n = _ascii_int(tok)
    if n is None or n < 1:
        raise Deny("BAD_NUMBER", line, f"count must be an integer >= 1, got {tok!r}")
    return n


def norm_hex(tok: str) -> str:
    return tok.lower()


# ---------------------------------------------------------------- execution


def _end_path(st: State) -> None:
    st.current = None


def _ensure_path(st: State) -> Path:
    if st.current is None:
        if st.pending_id is not None:
            pid, user = st.pending_id, True
            st.pending_id = None
        else:
            # auto ID = 1-based position in the document, whatever the
            # order of ID ops; user IDs can never look like p<n>.
            pid, user = f"p{len(st.paths) + 1}", False
        st.ids.add(pid)
        st.current = Path(
            id=pid, user_id=user, layer=st.layer, stroke=st.stroke,
            width=st.stroke_width, fill=st.fill, cap=st.cap, join=st.join,
            start=st.cursor,
        )
        st.paths.append(st.current)
    return st.current


def _point(st: State, xs: str, ys: str, line: int) -> tuple[Decimal, Decimal]:
    x, y = num(xs, line), num(ys, line)
    if not (0 <= x <= st.width and 0 <= y <= st.height):
        raise Deny("OUT_OF_CANVAS", line, f"({x}, {y}) outside 0..{st.width} x 0..{st.height}")
    return (x, y)


def _color_ref(st: State, tok: str, line: int) -> str:
    if HEX_RE.match(tok):
        return norm_hex(tok)
    if tok in st.colors:
        return st.colors[tok]
    raise Deny("UNKNOWN_COLOR", line, tok)


def _style_change(st: State) -> None:
    # A style change mid-stroke ends the current path; the next segment
    # starts a new one at the cursor with the new style.
    _end_path(st)


def apply(st: State, op: Op) -> None:
    a, ln = op.args, op.line
    name = op.name
    if name == "COLOR":
        if len(a) == 2:
            if not NAME_RE.match(a[0]):
                raise Deny("BAD_NAME", ln, a[0])
            if not HEX_RE.match(a[1]):
                raise Deny("BAD_COLOR", ln, a[1])
            st.colors[a[0]] = norm_hex(a[1])
            st.stroke = st.colors[a[0]]
        else:
            st.stroke = _color_ref(st, a[0], ln)
        _style_change(st)
    elif name == "WIDTH":
        w = num(a[0], ln)
        if not (0 < w <= min(st.width, st.height)):
            raise Deny("BAD_RANGE", ln, f"WIDTH must be > 0 and <= {min(st.width, st.height)}")
        st.stroke_width = w
        _style_change(st)
    elif name == "FILL":
        st.fill = "none" if a[0].lower() == "none" else _color_ref(st, a[0], ln)
        _style_change(st)
    elif name == "CAP":
        if a[0].lower() not in CAPS:
            raise Deny("BAD_ARGS", ln, f"CAP {'|'.join(CAPS)}")
        st.cap = a[0].lower()
        _style_change(st)
    elif name == "JOIN":
        if a[0].lower() not in JOINS:
            raise Deny("BAD_ARGS", ln, f"JOIN {'|'.join(JOINS)}")
        st.join = a[0].lower()
        _style_change(st)
    elif name == "LAYER":
        if not NAME_RE.match(a[0]):
            raise Deny("BAD_NAME", ln, a[0])
        if a[0] not in st.layers:
            st.layers.append(a[0])
        st.layer = a[0]
        _style_change(st)
    elif name == "PEN":
        mode = a[0].lower()
        if mode not in ("up", "down"):
            raise Deny("BAD_ARGS", ln, "PEN up|down")
        st.pen = mode
        if mode == "up":
            _end_path(st)
    elif name == "MOVE":
        p = _point(st, a[0], a[1], ln)
        if st.pen == "down":
            _ensure_path(st).segments.append(("L", p))
        else:
            _end_path(st)
        st.cursor = p
    elif name == "LINE":
        p = _point(st, a[0], a[1], ln)
        _ensure_path(st).segments.append(("L", p))
        st.cursor = p
    elif name == "QUAD":
        c = _point(st, a[0], a[1], ln)
        p = _point(st, a[2], a[3], ln)
        _ensure_path(st).segments.append(("Q", c + p))
        st.cursor = p
    elif name == "CURVE":
        c1 = _point(st, a[0], a[1], ln)
        c2 = _point(st, a[2], a[3], ln)
        p = _point(st, a[4], a[5], ln)
        _ensure_path(st).segments.append(("C", c1 + c2 + p))
        st.cursor = p
    elif name == "CLOSE":
        if st.current is None:
            raise Deny("NO_PATH", ln, "CLOSE needs an open path")
        st.current.closed = True
        st.cursor = st.current.start
        _end_path(st)
    elif name == "ID":
        pid = a[0]
        if not NAME_RE.match(pid):
            raise Deny("BAD_NAME", ln, pid)
        if RESERVED_ID_RE.match(pid):
            raise Deny("RESERVED_ID", ln, f"{pid} (p<n> and layer-* are reserved)")
        if pid in st.ids or pid == st.pending_id:
            raise Deny("DUP_ID", ln, pid)
        if st.current is not None:
            if st.current.user_id:
                raise Deny("ID_ALREADY_SET", ln, f"current path is {st.current.id}")
            st.ids.discard(st.current.id)
            st.current.id, st.current.user_id = pid, True
            st.ids.add(pid)
        else:
            if st.pending_id is not None:
                raise Deny("ID_ALREADY_SET", ln, f"pending {st.pending_id}")
            st.pending_id = pid
    else:  # pragma: no cover - parse_program rejects unknown ops
        raise Deny("UNKNOWN_OP", ln, name)


def _new_state(canvas: Op) -> State:
    a, ln = canvas.args, canvas.line
    dims = []
    for t in a[:2]:
        d = _ascii_int(t)
        if d is None or not (MIN_DIM <= d <= MAX_DIM):
            raise Deny("BAD_RANGE", ln, f"CANVAS sides must be integers {MIN_DIM}..{MAX_DIM}")
        dims.append(d)
    bg = None
    if len(a) == 3:
        if not HEX_RE.match(a[2]):
            raise Deny("BAD_COLOR", ln, a[2])
        bg = norm_hex(a[2])
    return State(width=dims[0], height=dims[1], background=bg)


def _replay(canvas: Op, applied: list[Op]) -> State:
    st = _new_state(canvas)
    for op in applied:
        apply(st, op)
    return st


def _trace_entry(seq: int, op: Op, st: State) -> dict:
    return {
        "seq": seq,
        "line": op.line,
        "op": op.name,
        "args": list(op.args),
        "cursor": [float(st.cursor[0]), float(st.cursor[1])],
        "pen": st.pen,
        "path": st.current.id if st.current else None,
        "paths": len(st.paths),
    }


def run(source: str) -> Result:
    """Run a whole program. Raises Deny on any fault; never partial output."""
    if not isinstance(source, str):
        raise Deny("BAD_ARGS", 0, "program must be text")
    ops = parse_program(source)
    if not ops:
        raise Deny("NO_CANVAS", 0, "empty program")
    if ops[0].name != "CANVAS":
        raise Deny("NO_CANVAS", ops[0].line, f"{ops[0].name} before CANVAS")
    canvas = ops[0]
    st = _new_state(canvas)
    applied: list[Op] = []
    redo: list[Op] = []
    trace: list[dict] = [_trace_entry(0, canvas, st)]
    save: str | None = None
    for seq, op in enumerate(ops[1:], start=1):
        if op.name == "CANVAS":
            raise Deny("SECOND_CANVAS", op.line, "CANVAS only once")
        if op.name == "UNDO":
            n = count(op.args[0], op.line) if op.args else 1
            if n > len(applied):
                raise Deny("UNDO_EMPTY", op.line, f"UNDO {n} with {len(applied)} ops")
            for _ in range(n):
                redo.append(applied.pop())
            st = _replay(canvas, applied)
        elif op.name == "REDO":
            n = count(op.args[0], op.line) if op.args else 1
            if n > len(redo):
                raise Deny("REDO_EMPTY", op.line, f"REDO {n} with {len(redo)} undone")
            for _ in range(n):
                again = redo.pop()
                apply(st, again)
                applied.append(again)
        elif op.name == "SAVE":
            if not SAVE_RE.match(op.args[0]):
                raise Deny("BAD_ARGS", op.line, "SAVE needs a plain .svg file name, no folders")
            save = op.args[0]
        else:
            apply(st, op)
            applied.append(op)
            redo.clear()
        trace.append(_trace_entry(seq, op, st))
    if st.pending_id is not None:
        raise Deny("UNUSED_ID", ops[-1].line, f"ID {st.pending_id} never got a path (ID names the OPEN path or the next one: put it before CLOSE / PEN up)")
    return Result(state=st, trace=trace, save=save)


# ---------------------------------------------------------------- inspection


def fmt(d: Decimal) -> str:
    try:
        s = format(d.quantize(Q, rounding=ROUND_HALF_EVEN), "f")
    except (InvalidOperation, AttributeError, TypeError):
        raise ValueError(f"cannot format {d!r} to 0.001") from None
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _path_points(p: Path) -> list[tuple[Decimal, Decimal]]:
    pts = [p.start]
    for _cmd, vals in p.segments:
        pts += [(vals[i], vals[i + 1]) for i in range(0, len(vals), 2)]
    return pts


def state_dict(st: State) -> dict:
    """JSON-ready snapshot (schema isyvg.state.v1) so an agent can read
    where the pen is and what is on the canvas without seeing pixels."""
    paths = []
    for p in st.paths:
        pts = _path_points(p)
        xs, ys = [x for x, _ in pts], [y for _, y in pts]
        paths.append({
            "id": p.id,
            "layer": p.layer,
            "segments": len(p.segments),
            "closed": p.closed,
            # hull of on-curve AND control points: contains the curve
            "control_bbox": [fmt(min(xs)), fmt(min(ys)), fmt(max(xs)), fmt(max(ys))],
            "stroke": p.stroke,
            "width": fmt(p.width),
            "fill": p.fill,
        })
    return {
        "schema": "isyvg.state.v1",
        "canvas": {"width": st.width, "height": st.height, "background": st.background},
        "cursor": [fmt(st.cursor[0]), fmt(st.cursor[1])],
        "pen": st.pen,
        "style": {"stroke": st.stroke, "width": fmt(st.stroke_width), "fill": st.fill,
                  "cap": st.cap, "join": st.join},
        "layer": st.layer,
        "layers": list(st.layers),
        "current_path": st.current.id if st.current else None,
        "paths": paths,
    }
