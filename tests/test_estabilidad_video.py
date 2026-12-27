"""Temporal noise, moving edges and exact holds in the video pipeline."""

import shutil
from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")
from PIL import Image, ImageSequence  # noqa: E402

from isyvg.escenas import cycles, video  # noqa: E402


def test_quiet_fur_settles_without_smearing_a_moving_edge():
    # Alternating light and dark strands, noisy samples and a fast occluder.
    rng = np.random.default_rng(17)
    fondo = np.full((20, 80, 3), 60, np.uint8)
    fondo[:, ::2] = 150
    entrada = rng.integers(-4, 5, (12, *fondo.shape)) + fondo
    for i, cuadro in enumerate(entrada):
        cuadro[:, 4 * i:4 * i + 3] = [254, 12, 0]
    salida = np.stack([np.asarray(f) for f in cycles._estabilizar(map(Image.fromarray, entrada.astype(np.uint8)))])
    assert entrada.shape == salida.shape
    assert np.array_equal(entrada[..., 0] == 254, salida[..., 0] == 254)
    assert np.abs(salida.astype(int)[:, :, 52:] - fondo[:, 52:]).mean() < 1
    # The revealed background has no trace of the moving red strip.
    assert np.abs(salida.astype(int) - fondo)[entrada[..., 0] != 254].max() <= 4


def test_holds_repeat_exactly_and_block_future_frames():
    a, b = (Image.new("RGB", (5, 5), (v, v, v)) for v in (100, 109))
    assert list(cycles._estabilizar([])) == []
    assert list(cycles._estabilizar([a])) == [a]
    assert list(cycles._estabilizar([a, None, None, b])) == [a, None, None, b]


def test_slow_changes_accumulate_since_the_last_render():
    def plano(x):
        cosa = SimpleNamespace(pose=(np.eye(3), np.array([x, 0, 0])), alto=0.1)
        return SimpleNamespace(cosas=[cosa])

    pasos = np.array([0, 3e-5, 6e-5])
    for cuerpo, pelo in [(pasos, pasos * 0), (pasos * 0, pasos)]:
        planos = list(map(plano, cuerpo))
        pelajes = {"bola": (None, pelo[:, None, None, None])}
        assert cycles._igual(planos, pelajes, 0, 1)
        assert not cycles._igual(planos, pelajes, 0, 2)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sin ffmpeg")
def test_gif_moving_edges_do_not_sparkle_on_the_table(tmp_path):
    # Both sides change so the unchanged centre lies inside the GIF update.
    mesa = np.random.default_rng(7).integers(80, 146, (40, 480, 3), dtype=np.uint8)
    for n in range(4):
        mesa[:, :24] = mesa[:, -24:] = (32 + 60 * n, 72, 12)
        Image.fromarray(mesa).save(tmp_path / f"cuadro_{n:03d}.png")
    _, gif = video.armar(tmp_path, "mesa", 24, gif=True)
    with Image.open(gif) as f:
        mitad = [np.asarray(im.convert("RGB"))[:, 48:-48] for im in ImageSequence.Iterator(f)]
    assert len(mitad) == 4 and all(np.array_equal(mitad[0], im) for im in mitad)
