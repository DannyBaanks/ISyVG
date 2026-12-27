# Pasillo 19

An original procedural action study for ISyVG. See [GUIA.md](GUIA.md) for playback, rendering and checks.

## Visual brief

The lower strip of [Adil Alimzhanov's post](https://x.com/adilinthewild/status/2132317680632009024) suggests a supermarket standoff, a claw striking a jaw, and a three-jaw silhouette. The reference was examined with ISyMCP (source SHA-256 3eab95f1636ace6ab65082982d9c69b1cb065e2f5153e5e36b14ab8f0ea519af). No source pixels, sound, tracking or image tracing enter the renderer. The printed strip is assembled from our own key drawings after staging. The guard's face, uniform, mechanisms, fight timing and resolution were designed here.

| Frames, inclusive | Action |
|---|---|
| 0–137 | Aisle 19, threat, eye and cheek plate |
| 138–209 | Ratchet and helmet reveal |
| 210–296 | Lunge, clash, slide |
| 297–383 | Launch, catch and transfer of weight |
| 384–456 | Throw, falling stock and broken floor |
| 457–575 | Recall and three-jaw pose |

## Scope of the test

The pen emits text in an oversized drawing area with a central camera. The standard ISyVG interpreter validates each drawing and writes SVG. Cairo and librsvg rasterize it. OpenCV and NumPy add glow, falloff and seeded grain. The score is synthesized separately with NumPy and SciPy. The experiment uses joint animation, drawn poses, procedural effects and analytical trajectories. There is no general contact solver. The chain crosses a quadratic arc and the slack is directed by the animator.

| Claim | Evidence |
|---|---|
| Same frame by index, in reverse scheduling on this machine | Compare the manifest signatures in evidence/release.log and evidence/replay.log. The checker also compares each row before accepting it. |
| Encoded timing and decode integrity, pixel sensitivity | evidence/audit.log |
| Existing suite | evidence/release-pytest.log |
| Environment and source baseline | evidence/host.log |
| Negative result | evidence/media.log shows the preliminary stacked edition adopted the still image's rate. Both inputs now have an explicit frame rate and encoding validates timing. |

The frame manifest stores index, SHA-256 of the text, SVG bytes, BGR pixels before encoding, then command count. The SHA-256 checks cover the actual drawings independently of the grain. Initial motion tests and their logs remain separate from the release. No prior render or reference file is required to generate a new movie.

**NOT_DEMONSTRATED** — portable pixel identity across rasterizers or CPU architectures, identical H.264 bitstreams across encoders, general manga interpretation, or visual parity with the reference. The airborne turn and mouth contacts remain stylized. This is an animation experiment, with no change to the interpreter or 4D claims.
