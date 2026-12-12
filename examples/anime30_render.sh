#!/usr/bin/env bash
# Render the 30 s anime shot: drawings (ISyVG) -> SVG -> PNG -> MP4 at 24 fps (on twos).
# usage: examples/anime30_render.sh OUT_DIR   (needs python3 and ffmpeg built with librsvg)
#
# Rasterizer: ffmpeg's librsvg decoder. ImageMagick 6's internal MSVG renderer
# ignores fill-opacity/stroke-opacity: transparent strokes come out black and
# translucent haze comes out opaque, so it must not be used for this shot.
set -euo pipefail
OUT="${1:?usage: $0 OUT_DIR}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$ROOT" PYTHONDONTWRITEBYTECODE=1
# capture first: with pipefail, `grep -q` closing the pipe early SIGPIPEs ffmpeg
DECODERS="$(ffmpeg -hide_banner -decoders 2>/dev/null)"
grep -q librsvg <<<"$DECODERS" \
  || { echo "ffmpeg without librsvg: cannot rasterize with opacity" >&2; exit 3; }
mkdir -p "$OUT/drawings" "$OUT/svg" "$OUT/png"
python3 "$ROOT/examples/anime30_gen.py" "$OUT/drawings"
ls "$OUT/drawings"/drawing_*.isyvg | xargs -P 8 -I{} bash -c '
  f="{}"; b=$(basename "$f" .isyvg)
  python3 -m isyvg.cli run "$f" -o "'"$OUT"'/svg/$b.svg" >/dev/null
  ffmpeg -hide_banner -loglevel error -y -i "'"$OUT"'/svg/$b.svg" "'"$OUT"'/png/$b.png"'
# 360 drawings, each held for two 24 fps frames -> 30 s
ffmpeg -y -loglevel error -framerate 12 -pattern_type glob -i "$OUT/png/drawing_*.png" \
  -r 24 -c:v libx264 -pix_fmt yuv420p -crf 18 "$OUT/anime30.mp4"
echo "DONE $OUT/anime30.mp4"
