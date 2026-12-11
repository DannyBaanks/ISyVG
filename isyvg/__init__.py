"""ISyVG: deterministic, programmable vector pen (text program -> SVG)."""

from .core import Deny, Result, State, parse_program, run, state_dict
from .svg import render_svg

__version__ = "0.1.0"


def run_to_svg(source: str) -> bytes:
    """Run a program and render it. Raises Deny; never partial output."""
    return render_svg(run(source).state)


__all__ = ["Deny", "Result", "State", "parse_program", "run", "run_to_svg",
           "render_svg", "state_dict", "__version__"]
