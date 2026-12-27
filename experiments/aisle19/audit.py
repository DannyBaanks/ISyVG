"""Check encoded streams and the signed-off frame list independently."""

import json
import subprocess
import sys
from pathlib import Path

from movie import FPS, SHOTS, frame
from raster import paint
from render import digest


def main():
    folder = Path(sys.argv[1])
    manifest = json.loads((folder / "frames.json").read_text())
    n = SHOTS[-1]
    if [r[0] for r in manifest] != list(range(n)):
        raise ValueError("noncontiguous timeline")
    print(
        "unique programs, SVGs, pixel buffers",
        *[len({r[k] for r in manifest}) for k in range(1, 4)],
    )
    print("total commands", sum(r[4] for r in manifest))
    for name, h in [("pasillo19.mp4", 720), ("pasillo19-manga.mp4", 1440)]:
        path = folder / name
        probe = json.loads(
            subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)]
            )
        )
        video, audio = probe["streams"]
        if (
            video["width"],
            video["height"],
            video["r_frame_rate"],
            int(video["nb_frames"]),
            float(video["duration"]),
            float(audio["duration"]),
            audio["channels"],
        ) != (1280, h, f"{FPS}/1", n, n / FPS, n / FPS, 2):
            raise ValueError(f"wrong streams {name}")
        subprocess.run(
            ["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-f", "null", "-"],
            check=True,
        )
        print(
            name,
            "full decode OK",
            video["nb_frames"],
            video["r_frame_rate"],
            video["duration"],
            audio["duration"],
        )
    code = frame(253)
    svg, im = paint(code, 253)
    if [digest(code.encode()), digest(svg), digest(im)] != manifest[253][1:4]:
        raise ValueError("isolated redraw differs")
    im[360, 640, 0] ^= 1
    if digest(im) == manifest[253][3]:
        raise ValueError("mutated buffer accepted")
    print("isolated 253 matched, single-bit pixel change rejected")


if __name__ == "__main__":
    main()
