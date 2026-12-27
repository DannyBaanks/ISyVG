#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
out="${1:-$HOME/Vídeos/Pasillo-19/Ink19-$(date +%Y%m%d-%H%M%S)}"
mkdir "$out"
out="$(realpath "$out")"
echo "$out"
{
    date -u
    pwd
    git rev-parse HEAD
    uname -sm
    python3 --version
    python3 -c 'import numpy,cv2,scipy;print(numpy.__version__,cv2.__version__,scipy.__version__)'
    ffmpeg -version | sed -n '1p'
    dpkg-query -W librsvg2-2 libcairo2
    sha256sum *.py run.sh ../aisle19/evidence/frames.json
} > "$out/environment.txt"
{
    set -x
    python3 control.py
    for mode in A B reverse shuffle single; do
        python3 bench.py "$mode" "$out"
    done
    python3 -m pytest -q -s test_ink.py
    python3 look.py "$out"
    echo 'exit=0'
} 2>&1 | tee "$out/run.log"
(cd "$out"; sha256sum *.json *.mp4 *.png *.txt run.log editable-253/* frames/* > SHA256SUMS)
