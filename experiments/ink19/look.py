"""Render diagnostic views without changing either original movie or edit files."""

import json
from math import dist
from pathlib import Path
import sys, subprocess
import cv2
import numpy as np
import plate
from checks import visible, emitted, plain, raw, diagram
from control import FRAMES, MARKS, raster, movie, isyvg, sha, pen


def save(path, im):
    if path.exists() or not cv2.imwrite(str(path), im):
        raise OSError(path)


def small(im):
    return cv2.resize(im, (480, 270), interpolation=cv2.INTER_AREA)


def delivery(out):
    a, b = [
        {
            row["frame"]: row["hashes"]
            for row in json.loads((out / (key + ".json")).read_text())["rows"]
        }
        for key in ("A", "B")
    ]
    frames = out / "frames"
    frames.mkdir()
    edit = out / "editable-253"
    edit.mkdir()
    tracking = {}
    blind = [[], []]
    for f in FRAMES:
        code, s = plate.draw(f)
        svg, final = raster.paint(code, f)
        old = movie.frame(f)
        original, base = raster.paint(old, f)
        for code_i, svg_i, im, ref in [(code, svg, final, b), (old, original, base, a)]:
            if [sha(code_i.encode()), sha(svg_i), sha(im)] != ref[f]:
                raise ValueError(("export differs", f))
        clean, sheet = plate.draw(f, fx=False)
        vector = isyvg.run_to_svg(clean)
        im = raw(vector)
        emitted(vector, sheet.marks)
        emitted(svg, s.marks)
        visible(vector, sheet.marks)
        for k in MARKS:
            if sheet.marks[k]["emitted"] != s.marks[k]["emitted"]:
                raise ValueError(("FX changed anchor", k, f))
        p = sheet.marks["contact-tooth"]["emitted"]
        q = sheet.marks["contact-nail"]["emitted"]
        if 248 <= f <= 254 and dist(p, q) > 0.01:
            raise ValueError(("lost contact", f))
        tracking[f] = dict(
            marks=sheet.marks,
            gap_px=round(dist(p, q), 3),
            clean_ops=sum(sheet.ops.values()),
        )
        hidden = [k for k in MARKS if sheet.marks[k]["visibility"] != "visible"]
        if hidden:
            print("occluded/cropped", f, hidden)
        diag = diagram(im, sheet.marks)
        for tag, image in [
            ("B", final),
            ("AB", np.hstack([base, final])),
            ("track", diag),
            ("clean", im),
        ]:
            save(frames / f"{tag}{f}.png", image)
        if f in (246, 253, 257):
            control = plain(plate.base_clean(f))
            blind[0].append(small(control))
            blind[1].append(small(im))
        if f == 253:
            (edit / "frame.isyvg").write_text(code)
            (edit / "full.svg").write_bytes(svg)
            (edit / "camera.svg").write_bytes(
                svg.replace(
                    b'width="8192" height="8192" viewBox="0 0 8192 8192"',
                    f'width="1280" height="720" viewBox="{pen.OFFSET[0]} {pen.OFFSET[1]} 1280 720"'.encode(),
                    1,
                )
            )
            save(edit / "frame.png", final)
            for key, image in [
                ("A", base),
                ("B", final),
                ("A-clean", control),
                ("B-clean", im),
                ("contact", diagram(im, sheet.marks, True)),
                ("anchors", diag),
            ]:
                save(out / f"{key}-253.png", image)
            stages = (
                [control]
                + [plain(plate.draw(f, level, False)[0]) for level in [1, 2]]
                + [im]
            )
            save(out / "stages.png", np.hstack([small(pic) for pic in stages]))
            save(
                out / "stages-HD.png",
                np.vstack([np.hstack(stages[:2]), np.hstack(stages[2:])]),
            )
            for i in (2, 3):
                print(
                    "mean absolute 8-bit step at 480",
                    i,
                    cv2.absdiff(small(stages[i - 1]), small(stages[i])).mean(),
                )
    (out / "tracking.json").write_text(json.dumps(tracking, indent=1))
    save(out / "strip-1.png", np.hstack(blind[1]))
    save(out / "strip-2.png", np.hstack(blind[0]))
    save(out / "blind.png", np.vstack([np.hstack(row) for row in blind[::-1]]))
    print(
        "visible",
        sum(
            m["marks"][k]["visibility"] == "visible"
            for m in tracking.values()
            for k in MARKS
        ),
        "of",
        len(tracking) * len(MARKS),
    )
    print("frame gaps", [v["gap_px"] for v in tracking.values()])
    for tag in ("B", "AB", "clean", "track"):
        clip = out / (tag + ".mp4")
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-n",
                "-framerate",
                "24",
                "-start_number",
                "240",
                "-i",
                str(frames / (tag + "%d.png")),
                "-frames:v",
                "24",
                "-an",
                "-c:v",
                "libx264",
                "-threads",
                "3",
                "-preset",
                "fast",
                "-crf",
                "13",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(clip),
            ],
            check=True,
        )
        info = json.loads(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-count_frames",
                    "-select_streams",
                    "v:0",
                    "-show_entries",
                    "stream=width,height,r_frame_rate,nb_read_frames,duration",
                    "-of",
                    "json",
                    str(clip),
                ]
            )
        )["streams"][0]
        print(tag, info, flush=True)
        if (
            int(info["nb_read_frames"]),
            info["r_frame_rate"],
            float(info["duration"]),
            info["width"],
            info["height"],
        ) != (24, "24/1", 1.0, 2560 if tag == "AB" else 1280, 720):
            raise ValueError(info)


if __name__ == "__main__":
    delivery(Path(sys.argv[1]))
