# Ink19 — one-second contact study

Local opt-in study of the impact in Pasillo 19. The default movie and interpreter are unchanged. [Operator guide](GUIA.md). No reference images, video or generated assets are read by the drawing path.

## Protocol

- Control and preselected local coordinates are in control.py. The manifest from aisle19 is checked before comparing SHA-256 of UTF-8 program, SVG and uncompressed BGR in that order. The commands in run.sh launch fresh Python processes for each order. Random order uses seed 190253. No saved pose is read. The timer covers emission, interpretation and raster finish, excluding verification, disk writes and encoding. Peak RSS is for the whole worker including checks, in Linux KiB. No claim of isolated CPU conditions.
- plate.py uses the original camera transform. The upper terminal tooth drives a projected constraint on the second claw. A short compression envelope foreshortens the digits. Contact shadow and highlights are drawn analytically. This is an authored projection with a prescribed release, without a contact solver. Procedural material streams are keyed by region with ordered samples. The set of stroke indices must stay stable across time. Lag is evaluated at the requested time.
- checks.py reads the actual starting knot of each named SVG path. Its separate visibility pass toggles the witness colors to black and white, retaining occluders in draw order, and tests contrast in disjoint windows around the roots. This measures coverage, independent of whether the mark is salient to a viewer. The graphic impact frames intentionally cover the pose. Visibility uses the underlying clean drawings. The clean pass suppresses speed lines, flare, debris and camera finish for both variants.
- The trials caught an endpoint discrepancy on a closed stroke and double billing for nested effect calls in A. See evidence/precheck.log.gz. Exact endpoint widths and outermost-call accounting resolve these. An early pose hid the first nail under the adjacent finger in f247. Anticipation now lifts that finger before the load. Material light remains in the final stage because the small highlights and the tooth shadow are easier to inspect in the HD comparison.

## Claims limited to this run

| Hypothesis | Status | Evidence |
|---|---|---|
| A matches its baseline over the specified interval | DEMONSTRATED | base.log and A.json |
| B programs, SVGs and pixels reproduce in all requested orders and in isolated f253 | DEMONSTRATED | run.log and the per-order JSON records |
| The designated knots touch through load in the correct painter order | DEMONSTRATED | tracking.json, checks.py, look.py |
| The preselected roots follow their local geometry and survive in clean frames | DEMONSTRATED | tracking.json and validation.log, including the injected displacement |
| One accepted program per frame stays within the proposed budget | DEMONSTRATED | B.json, run.log and the CLI rejection test |
| Material contrast and weight read better | INFERRED | inspect blind.png before revealing the key |
| Human preference, full-surface stability, portability and parity with a studio | NOT_DEMONSTRATED | independent review pending |

All logs referenced above are under evidence/. Filtered clean and diagnostic files are for review. The picture-only clips exclude audio. Use the original movie for the rest of the sequence. No change of default is required for rollback.
