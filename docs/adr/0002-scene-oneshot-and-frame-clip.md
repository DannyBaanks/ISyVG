# ADR 0002 — Scene: one-shot shots (`loop`) and camera-frame clipping (`clip`)

Date: 2026-12-11. Status: accepted (branch `feat/grammar-v0`).

## Context

Scene v0 (ADR 0001) only described looping animations and inherited the core's
rule that every point must lie on the canvas. A 30 s anime shot needs two things
v0 could not express:

1. A shot that does not return to its first frame (a story, not a loop).
2. Cropping: a medium close-up frames the character so that the body leaves the
   bottom edge. The core fails closed on `OUT_OF_CANVAS`, so cropping was impossible.

## Decision

- `Scene.loop` (default `True`). With `False`, tracks may end on a different value
  than they start; the `LOOP_DISCONTINUOUS` check is skipped. Nothing else changes.
- `Scene.clip` (default `False`). With `True`, each shape is cropped to the frame
  by `isyvg/frame_clip.py` before it reaches the core: curves are flattened,
  closed shapes are clipped with Sutherland-Hodgman, open strokes with
  Liang-Barsky (they may split into pieces with ids `<id>`, `<id>_1`, ...).
  Shapes whose transformed control points are all inside are emitted unchanged
  (a Bezier lies in the hull of its control points), so uncropped scenes keep
  byte-identical output.

## Consequences

- The core is untouched and still fails closed for hand-written programs.
- Defaults preserve every existing output (full test suite unchanged).
- Cropped shapes lose their curve segments (they become dense polylines); the
  look is the same at the sampling used (8 per quadratic, 12 per cubic).
