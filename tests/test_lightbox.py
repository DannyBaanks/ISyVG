"""Contract tests for offline reference sheets and independent trace programs."""
import base64
import io
import json

import pytest

from isyvg import Deny, run
from isyvg.cli import main
from isyvg.lightbox import lightbox, trace_ink

Image = pytest.importorskip("PIL.Image")


def page(size=(24, 21), *, ink=True):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    if ink:
        im.paste("black", (1, 1, 23, 20))
        im.paste("white", (5, 5, 18, 17))
        im.paste("black", (8, 8, 13, 13))
    stream = io.BytesIO()
    im.save(stream, format="PNG")
    return stream.getvalue()


def model(sheet):
    return json.loads(sheet.split(b'id="data" type="application/json">')[1].split(b"</script>")[0])


def test_repeat_and_white_paper():
    sheet = lightbox(page(), frames=4)
    assert sheet == lightbox(page(), frames=4)
    data = model(sheet)
    assert data["sequence"] == [0] * 4
    assert data["bases"][0]["ops"] == ["CANVAS 24 21 #ffffff"]
    assert Image.open(io.BytesIO(base64.b64decode(data["guide"]))).getpixel((0, 0)) == (255, 255, 255)


def test_sequence_and_guide_isolation():
    program = """CANVAS 24 21
# </script><img> private
LAYER Tinta
MOVE 3 3
QUAD 0 1 7 8
CURVE 1 1 1 2 3 5
CLOSE
SAVE my-file.svg
"""
    a = lightbox(page(), [program, "CANVAS 24 21"], end=page(ink=False))
    b = lightbox(page(ink=False), [program, "CANVAS 24 21"])
    assert b"my-file" not in a and b"private" not in a
    assert model(a)["bases"] == model(b)["bases"]
    assert model(a)["sequence"] == [0, 1]
    drawing = model(a)["bases"][0]
    assert drawing["pen"] != "Tinta"
    path = run("\n".join(drawing["ops"])).state.paths[0]
    assert path == run(program).state.paths[0]
    assert drawing["paths"][0][-1] is True


@pytest.mark.parametrize("options", [
    dict(frames=241), dict(fps=0), dict(frames=0), dict(programs=["CANVAS 3 3"]),
    dict(programs=["CANVAS 24 21"]*2, frames=2), dict(end=page((28, 28))),
])
def test_bad_registration(options):
    with pytest.raises(ValueError):
        lightbox(page(), **options)


def test_deny_even_on_last_frame():
    with pytest.raises(Deny):
        lightbox(page(), ["CANVAS 24 21", "CANVAS 24 21\nMOVE 25 1"])


def test_nested_ink_and_budget():
    pytest.importorskip("cv2")
    src = trace_ink(page())
    assert src == trace_ink(page())
    state = run(src).state
    assert [p.fill for p in state.paths] == ["#000000", "#ffffff", "#000000"]
    assert all(p.closed and p.layer == "Calca" for p in state.paths)
    assert not run(trace_ink(page(ink=False))).state.paths
    with pytest.raises(ValueError, match="budget"):
        trace_ink(page(), budget=7)
    with pytest.raises(ValueError):
        trace_ink(page(), tolerance=float("nan"))


def test_cli_no_partial_output(tmp_path):
    guide, out = tmp_path/"ref.png", tmp_path/"sheet.html"
    ink = tmp_path/"frame.isyvg"
    args = ["lightbox", str(guide), "--ink", str(ink), "-o", str(out)]
    guide.write_bytes(b"bad png")
    ink.write_text("CANVAS 24 21")
    assert main(args) == 1 and not out.exists()
    guide.write_bytes(page())
    ink.write_text("CANVAS 24 21\nBOGUS")
    assert main(args) == 2 and not out.exists()
    ink.write_text("CANVAS 24 21")
    assert main(args) == 0
    saved = out.read_bytes()
    assert main(args) == 1 and out.read_bytes() == saved
