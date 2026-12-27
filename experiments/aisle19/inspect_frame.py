"""Expose one drawing without regenerating the movie or decoding an MP4."""

import argparse
from pathlib import Path

from movie import frame
from pen import OFFSET
from raster import cv2, paint
from render import digest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("index", type=int)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    code = frame(args.index)
    svg, img = paint(code, args.index)
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    (out / "frame.isyvg").write_text(code)
    (out / "full.svg").write_bytes(svg)
    # Convenience view only. Keep full.svg byte-for-byte identical to ISyVG output.
    view = svg.replace(
        b'width="8192" height="8192" viewBox="0 0 8192 8192"',
        f'width="1280" height="720" viewBox="{OFFSET[0]} {OFFSET[1]} 1280 720"'.encode(),
        1,
    )
    (out / "camera.svg").write_bytes(view)
    if not cv2.imwrite(str(out / "frame.png"), img):
        raise RuntimeError("cannot write preview")
    print(args.index, digest(code.encode()), digest(svg), digest(img))


if __name__ == "__main__":
    main()
