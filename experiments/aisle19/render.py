"""Render or verify the same vector programs in separate worker processes."""

import argparse
import hashlib
import json
import multiprocessing as mp
import subprocess
from pathlib import Path

from movie import FPS, SHOTS, frame
from raster import cv2, np, paint
from score import compose


def digest(data):
    return hashlib.sha256(data).hexdigest()


def render(f):
    code = frame(f)
    svg, image = paint(code, f)
    row = [f, digest(code.encode()), digest(svg), digest(image), code.count("\n")]
    return row, image if not verify_only else None


def init(verify):
    global verify_only
    verify_only = verify


def comic():
    tiles = []
    # Re-stage the action with three portrait crops from our own drawings.
    for f, x, y, w, h in [
        (223, 107, 15, 1040, 685),
        (252, 427, 0, 440, 720),
        (544, 105, 38, 1024, 676),
    ]:
        img = paint(frame(f), f)[1][y : y + h, x : x + w]
        if f == 223:
            # Keep both subjects in the wide shot, with two reaction inserts.
            top = paint(frame(80), 80)[1][36:456, 287:1090]
            bottom = paint(frame(126), 126)[1][171:489, 305:1065]
            img = np.vstack(
                [
                    cv2.resize(top, (420, 223)),
                    cv2.resize(img, (420, 294)),
                    cv2.resize(bottom, (420, 187)),
                ]
            )
        if f == 544:
            img = paint(frame(544), 544)[1][:, 201:1080]
            detail = paint(frame(153), 153)[1][62:546, 171:1074]
            img = np.vstack(
                [cv2.resize(detail, (420, 271)), cv2.resize(img, (420, 433))]
            )
        gray = cv2.cvtColor(
            cv2.resize(img, (420, 704), interpolation=cv2.INTER_AREA),
            cv2.COLOR_BGR2GRAY,
        )
        i, j = np.indices(gray.shape)
        screen = 18 * (np.sin(1.4 * (i + j)) + np.sin(1.4 * (i - j)))
        toned = np.clip((gray.astype(float) - 31) * 2.56 + screen, 0, 255)
        toned[cv2.Canny(gray, 60, 120) > 0] = 0
        tile = cv2.cvtColor(toned.astype(np.uint8), cv2.COLOR_GRAY2BGR)
        tile[:4] = tile[-4:] = tile[:, :4] = tile[:, -4:] = 6
        tiles.append(tile)
    return cv2.copyMakeBorder(
        np.hstack(tiles), 8, 8, 10, 10, cv2.BORDER_CONSTANT, value=(255, 255, 255)
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--jobs", type=int, default=5)
    args = parser.parse_args()
    out = args.out
    manifest = out / "frames.json"
    n = SHOTS[-1]
    if not args.verify:
        out.mkdir(parents=True, exist_ok=False)
        compose(out / "sound.wav")
        cv2.imwrite(str(out / "vinetas.png"), comic())
        encoder = subprocess.Popen(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-n",
                "-f",
                "rawvideo",
                "-pixel_format",
                "bgr24",
                "-video_size",
                "1280x720",
                "-framerate",
                str(FPS),
                "-i",
                "-",
                "-i",
                str(out / "sound.wav"),
                "-c:v",
                "libx264",
                "-threads",
                "4",
                "-preset",
                "fast",
                "-crf",
                "17",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                str(out / "pasillo19.mp4"),
            ],
            stdin=subprocess.PIPE,
        )
    else:
        reference = json.loads(manifest.read_text())
        if len(reference) != n:
            raise ValueError("incomplete manifest")
    rows = []
    gallery = []
    with mp.Pool(args.jobs, initializer=init, initargs=(args.verify,)) as pool:
        indices = range(n - 1, -1, -1) if args.verify else range(n)
        for row, img in pool.imap(render, indices):
            f = row[0]
            if args.verify:
                if row != reference[f]:
                    raise ValueError(f"frame {f} mismatch")
            else:
                encoder.stdin.write(img.tobytes())
                if f in (
                    31,
                    80,
                    126,
                    155,
                    190,
                    229,
                    253,
                    281,
                    310,
                    340,
                    376,
                    397,
                    430,
                    485,
                    525,
                    547,
                ):
                    gallery.append(
                        cv2.resize(img, (480, 270), interpolation=cv2.INTER_AREA)
                    )
            rows.append(row)
            if len(rows) % 96 == 0:
                print(len(rows), flush=True)
    if not args.verify:
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError("encoder failure")
        manifest.write_text(json.dumps(rows, indent=1) + "\n")
        cv2.imwrite(
            str(out / "planos.jpg"),
            np.vstack([np.hstack(gallery[i : i + 4]) for i in range(0, 16, 4)]),
        )
        subprocess.run(
            [
                "ffmpeg",
                "-n",
                "-loglevel",
                "error",
                "-i",
                str(out / "pasillo19.mp4"),
                "-framerate",
                str(FPS),
                "-loop",
                "1",
                "-i",
                str(out / "vinetas.png"),
                "-filter_complex",
                "[0:v][1:v]vstack=inputs=2:shortest=1[v]",
                "-map",
                "[v]",
                "-map",
                "0:a",
                "-c:a",
                "copy",
                "-c:v",
                "libx264",
                "-threads",
                "5",
                "-crf",
                "18",
                "-preset",
                "fast",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(out / "pasillo19-manga.mp4"),
            ],
            check=True,
        )
        for name in ("pasillo19.mp4", "pasillo19-manga.mp4"):
            video = json.loads(
                subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-select_streams",
                        "v:0",
                        "-show_entries",
                        "stream=nb_frames,r_frame_rate,duration",
                        "-of",
                        "json",
                        str(out / name),
                    ]
                )
            )["streams"][0]
            if (
                int(video["nb_frames"]),
                video["r_frame_rate"],
                float(video["duration"]),
            ) != (n, f"{FPS}/1", n / FPS):
                raise ValueError(f"Timing mismatch {name} {video}")
            print(name, video)
    print(
        "verified" if args.verify else "rendered",
        len(rows),
        "unique BGR",
        len({r[3] for r in rows}),
        "max ops",
        max(r[4] for r in rows),
        "manifest",
        digest(manifest.read_bytes()),
    )


if __name__ == "__main__":
    main()
