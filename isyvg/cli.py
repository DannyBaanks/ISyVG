"""isyvg CLI.

  isyvg run  PROG [-o OUT.svg] [--trace T.json] [--state]
  isyvg check PROG                      # validate only; prints isyvg.state.v1
  isyvg flow-trace TRACE.json [--scale K] [-o OUT.isyvg]   # experiment

PROG may be '-' for stdin. Exit codes: 0 ok, 2 DENY, 1 usage/IO error.
Output for `run`: -o wins; otherwise the program's SAVE name (relative to
the program's folder); otherwise SVG on stdout.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import Deny, run, state_dict
from .svg import render_svg


def _read(src: str) -> tuple[str, Path]:
    if src == "-":
        return sys.stdin.read(), Path.cwd()
    p = Path(src)
    return p.read_text(encoding="utf-8"), p.resolve().parent


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="isyvg", description="Deterministic vector pen -> SVG")
    ap.add_argument("--version", action="version", version=f"isyvg {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run a .isyvg program and write SVG")
    r.add_argument("program")
    r.add_argument("-o", "--output")
    r.add_argument("--trace", help="write the op trace as JSON")
    r.add_argument("--state", action="store_true", help="print isyvg.state.v1 JSON on stderr")

    c = sub.add_parser("check", help="validate a program, print its final state")
    c.add_argument("program")

    f = sub.add_parser("flow-trace", help="EXPERIMENT: FLOW ExecutionTrace -> .isyvg")
    f.add_argument("trace")
    f.add_argument("--scale", type=int, default=8)
    f.add_argument("-o", "--output")

    a = ap.parse_args(argv)
    try:
        if a.cmd == "flow-trace":
            from .adapters.flow_trace import trace_to_isyvg

            data = json.loads(Path(a.trace).read_text(encoding="utf-8"))
            text = trace_to_isyvg(data, scale=a.scale)
            if a.output:
                Path(a.output).write_text(text, encoding="utf-8")
            else:
                sys.stdout.write(text)
            return 0

        source, base = _read(a.program)
        result = run(source)
        if a.cmd == "check":
            print(json.dumps(state_dict(result.state), indent=2))
            return 0

        svg = render_svg(result.state)
        if a.trace:
            Path(a.trace).write_text(json.dumps(result.trace, indent=1) + "\n", encoding="utf-8")
        if a.state:
            print(json.dumps(state_dict(result.state), indent=2), file=sys.stderr)
        if a.output:
            out = Path(a.output)  # the user's own choice: anywhere they say
        elif result.save:
            out = base / result.save
            # Defence in depth: the program's SAVE must stay in its folder,
            # symlinks included. The core already rejects folder names.
            if out.resolve().parent != base.resolve():
                print(f"ERROR SAVE {result.save} escapes {base}", file=sys.stderr)
                return 1
        else:
            out = None
        if out is None:
            sys.stdout.buffer.write(svg)
        else:
            out.write_bytes(svg)
            print(f"OK {out} {len(svg)} bytes paths={len(result.state.paths)}", file=sys.stderr)
        return 0
    except Deny as e:
        print(str(e), file=sys.stderr)
        return 2
    except (OSError, ValueError) as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
