"""Grammar demo: a row of seeded trees (same grammar, different seeds) in one scene.

    python3 examples/grammar_demo.py OUT.isyvg

Writes plain ISyVG text; render with `python3 -m isyvg.cli run OUT.isyvg -o OUT.svg`.
Same command twice gives byte-identical output.
"""

from __future__ import annotations

import sys
from pathlib import Path

from isyvg.grammar import TreeParams, tree_symbol
from isyvg.scene import Instance, Scene

W, H = 1000, 500
PALETTE = {"clear": "#00000000", "sky": "#14102e", "trunk": "#4a2c2a",
           "blossom": "#ffb7d0", "ground": "#2e2150"}
SEEDS = [1, 2, 3, 4, 5]


def build() -> Scene:
    sc = Scene(W, H, PALETTE["sky"], PALETTE)
    base = TreeParams(depth=5, trunk=110.0, decay=0.7)
    for i, seed in enumerate(SEEDS):
        # seed picks the shape; params vary a little by position, not by randomness
        p = TreeParams(depth=base.depth, trunk=base.trunk - 8 * i, decay=base.decay,
                       spread=base.spread, jitter=base.jitter, split=base.split,
                       width=base.width, stroke=base.stroke, leaf=base.leaf,
                       leaf_size=base.leaf_size)
        sym = tree_symbol(f"arbol{seed}", seed, p)
        sc.add_symbol(sym)
        sc.add_instance(Instance(f"t{seed}", sym.name, "primer_plano", z=i / (len(SEEDS) - 1),
                                 pivot=(0, 0), tx=100 + i * 200, ty=470))
    return sc


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    Path(argv[1]).write_text(build().frame_program(0, 1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
