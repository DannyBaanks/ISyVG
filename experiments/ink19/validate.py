"""Audit witness continuity independently of the encoder and of the overlay."""

import sys
import json
from pathlib import Path
from math import dist
from control import FRAMES, MARKS, isyvg, sha
from plate import draw
from checks import emitted


def audit(out):
    ledger = json.loads((out / "tracking.json").read_text())
    if list(map(int, ledger)) != list(FRAMES):
        raise ValueError("incomplete timeline")
    for key, anchor in MARKS.items():
        rows = [ledger[str(f)]["marks"][key] for f in FRAMES]
        for f, m in zip(FRAMES, rows):
            if tuple(m["local"]) != anchor or dist(m["emitted"], m["xy"]) > 0.008:
                raise ValueError((f, key, "unbound root"))
            if m["visibility"] != "visible":
                raise ValueError((f, key, "inspect occlusion"))
        print(key, "minimum root contrast", min(m["contrast"] for m in rows))
    print(
        "maximum root error",
        max(
            dist(m["emitted"], m["xy"])
            for r in ledger.values()
            for m in r["marks"].values()
        ),
    )
    code, s = draw(253, fx=False)
    rows = code.splitlines()
    root = rows.index("ID fur-digit1") + 1
    op, x, y = rows[root].split()
    if op != "MOVE":
        raise ValueError(op)
    rows[root] = f"MOVE {float(x) + 4:.2f} {y}"
    svg = isyvg.run_to_svg("\n".join(rows))
    try:
        emitted(svg, s.marks)
    except ValueError as error:
        if str(error) != "fur-digit1 geometry mismatch":
            raise
        print("shifted emitted root rejected:", error)
    else:
        raise ValueError("accepted bad geometry")
    data = json.loads((out / "B.json").read_text())
    row = next(r for r in data["rows"] if r["frame"] == 253)
    for name, want in zip(["frame.isyvg", "full.svg"], row["hashes"]):
        if sha((out / "editable-253" / name).read_bytes()) != want:
            raise ValueError(name)
    print("editable f253 matches release")


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
