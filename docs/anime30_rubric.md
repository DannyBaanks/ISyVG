# anime30 v2 — rubric (M4)

Video: `docs/anime30.mp4` (v2, approved by Danny 2026-12-11; sha256 `3edb5ad372a6522679be69a632542e9c96ad7eaca6deb9d2a6d61ee6236d1de5`),
30.000 s, 960x540, 24 fps, 720 frames = 360 drawings on twos. Contact sheet:
`docs/anime30_v2_contact.png` (1, 4, 7, 9.2, 10.5, 12.5, 15, 18, 21, 23, 26, 29.8 s).
Rendered by `examples/anime30_render.sh` (ISyVG -> SVG -> librsvg -> H.264) in ~12 s.
The previous version (v1) is kept as `docs/anime30_v1.mp4`, byte-identical.

Scoring: 0 = absent, 1 = partial, 2 = met with evidence. Pass mark set by the
plan: 14/20 **and** human approval. This is a self-assessment; it is not a
claim of studio equivalence.

| # | Item | Score | Evidence | What is missing |
|---|---|---|---|---|
| 1 | Organic silhouettes | 1 | Character: face, neck, dress, legs, arm, crown and flowing hair are Catmull-Rom loops (`isyvg/shapes.py`, `examples/anime30_gen.py`). | Background ridges are still straight-edged polygons; the tree is stick strokes with blob blossoms. |
| 2 | Variable line weight | 2 | Per stroke: tapered lashes (1.0 to 3.6 px), hair strands and dress fold fading to a point, resting mouth (`brush.taper_stroke`). Per shot: medium shot draws lines at 2x. | Outer contours are still uniform width. |
| 3 | 8 or more key poses | 2 | 9 drawn key poses (arm: rest, anticipation, open, flick at several angles; hair: rest, swept L/R, settle) plus 3 eye drawings and 2 mouth drawings. Gate `test_m1_at_least_eight_key_poses`. | |
| 4 | In-betweens without pops | 2 | Arm moves on arcs (bone angle + bone-space morph). Gates: no self-intersection in any of 360 drawings; arm step <= 25 % of limb; step change <= 4 px between drawings; hair <= 6 px (`tests/test_character.py`). | Gate threshold for the arm was recalibrated from the plan's 6 px (documented deviation, measured). |
| 5 | Textured backgrounds | 1 | 48-band sky gradient, 90 stipple dots on the near range, 70 grass tufts with lit tips, shadow faces on peaks (`tests/test_background.py`). | Texture is sparse and geometric; no painted brushwork or detail at medium-shot scale (the medium shot uses sky + bokeh only). |
| 6 | Light and haze | 2 | Translucent sun glow rings; atmospheric haze as alpha ramps with no hard edge; peak shadow faces and character cel shade both on the side away from the sun (`test_cel_shade_is_on_the_side_away_from_the_sun`); warm cloud rims. | |
| 7 | 4 beats with action | 2 | `docs/anime30_storyboard.md`; gates `test_beats_cover_exactly_360_drawings_contiguously`, `test_every_beat_has_action`. | |
| 8 | Camera with intent | 2 | Pan right (beats 1-2), crane up (beat 4), two cuts wide/medium/wide matched on action (`test_camera_has_two_moves`, `test_cuts_match_on_action`). Medium shot is cropped through `Scene.clip` (ADR 0002). | No push-in/zoom move inside a set-up. |
| 9 | Hair with lag | 2 | Long hair follows the head 3 drawings late, overshoots 30 % and settles (`test_hair_follows_the_head_late_and_overshoots`). | Only the head drives it; the arm wave does not. |
| 10 | Animated on twos | 2 | Before the codec: 720 frames, 360 unique, 360/360 identical pairs. In the MP4: mean abs diff 0.007 within pairs vs 0.538 across pairs (H.264 does not reproduce duplicates bit-exactly). | |

**Self-score: 18/20** (above the plan's 14/20 mark).

Not met by this rubric, stated plainly:
- Human approval (M4 acceptance): given by Danny on 2026-12-11; v2 replaced `docs/anime30.mp4`. Push/merge not approved yet.
- The look is a clean, simple TV-anime style. Character acting is one gesture
  (notice, wave, lower); there is no dialogue, no lip sync, no second character,
  no effects animation.
- "Studio level" is operationalized by this rubric; the rubric is not proof of it.

Engine work this needed (all on `feat/grammar-v0`, not pushed):
`isyvg/shapes.py`, `isyvg/morph.py` (M0), the arm rig (M1), `Scene.loop`,
`Scene.clip` + `isyvg/frame_clip.py` (ADR 0002), the M2 background module, and a
librsvg render path (ImageMagick 6's MSVG ignores fill/stroke opacity).
