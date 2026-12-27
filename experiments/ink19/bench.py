"""Each command has a fresh interpreter. Time generation through raw BGR, not I/O."""

import argparse
import json
import random
import resource
import statistics
import time
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from control import pen

import plate
from control import FRAMES, baseline, isyvg, movie, raster, sha


def measure_a(f):
    # A second untimed emission counts the unmodified functions including style state.
    counts = Counter(canvas=1)
    depth = 0

    def meter(name, fn):
        def call(*a, **kw):
            nonlocal depth
            depth += 1
            first = len(pen.ops)
            result = fn(*a, **kw)
            depth -= 1
            if not depth:
                counts[name] += len(pen.ops) - first
            return result

        return call

    with ExitStack() as stack:
        for key, name in dict(
            aisle="set",
            box="set",
            skull="skull",
            limb="arm",
            jaw="jaw",
            path="paw",
            paw="paw",
            rush="effects",
            shock="effects",
            dust="effects",
        ).items():
            stack.enter_context(
                patch.object(movie, key, meter(name, getattr(movie, key)))
            )
        code = movie.frame(f)
    return code, counts


def bench(kind, out):
    ref = baseline()
    seq = list(FRAMES)
    if kind == "reverse":
        seq.reverse()
    if kind == "shuffle":
        random.Random(190253).shuffle(seq)
    if kind == "single":
        seq = [253]
    rows = []
    for f in seq:
        before = time.perf_counter()
        if kind == "A":
            code = movie.frame(f)
        else:
            code, s = plate.draw(f)
        svg, im = raster.paint(code, f)
        ms = (time.perf_counter() - before) * 1000
        hashes = [sha(code.encode()), sha(svg), sha(im)]
        if kind == "A":
            check, counts = measure_a(f)
            if check != code or hashes != ref[f][1:4]:
                raise ValueError(("A mismatch", f))
        else:
            counts = s.ops
        ops = len(isyvg.parse_program(code))
        if sum(counts.values()) != ops or ops > 18000:
            raise ValueError((kind, f, counts, ops))
        rows.append(
            dict(
                frame=f,
                hashes=hashes,
                ops=ops,
                families=counts,
                svg_bytes=len(svg),
                ms=round(ms, 3),
            )
        )
    summary = dict(
        run=kind,
        n=len(rows),
        workers=1,
        peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    for key in ("ops", "svg_bytes", "ms"):
        vals = [r[key] for r in rows]
        summary[key] = dict(median=statistics.median(vals), maximum=max(vals))
    with (out / (kind + ".json")).open("x") as fp:
        json.dump(dict(summary=summary, rows=rows), fp, indent=1)
    print(summary, flush=True)
    if kind not in ("A", "B"):
        first = {
            r["frame"]: r["hashes"]
            for r in json.loads((out / "B.json").read_text())["rows"]
        }
        for r in rows:
            if first[r["frame"]] != r["hashes"]:
                raise ValueError(("first mismatch", r["frame"]))
        print("exact program/SVG/BGR match", kind, len(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=["A", "B", "reverse", "shuffle", "single"])
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    bench(args.kind, args.out)
