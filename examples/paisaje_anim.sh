#!/usr/bin/env bash
# Animation of examples/paisaje_gen.py: 24 frames of ISyVG programs, each
# rendered by the engine (isyvg run), then joined into a GIF with ImageMagick.
# Usage: examples/paisaje_anim.sh [out.gif] [workdir]
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
gif="${1:-$here/docs/paisaje_anim.gif}"
work="${2:-$(mktemp -d)}"
N=24
for i in $(seq 0 $((N - 1))); do
  f=$(printf %02d "$i")
  ISYVG_FRAMES=$N ISYVG_FRAME=$i python3 "$here/examples/paisaje_gen.py" >/dev/null
  python3 -m isyvg.cli run "$here/examples/frames/frame_$f.isyvg" -o "$work/f$f.svg" >/dev/null
  convert -density 96 "$work/f$f.svg" "$work/f$f.png"
done
convert -delay 8 -loop 0 "$work"/f*.png "$gif"
echo "wrote $gif from $N frames in $work"
