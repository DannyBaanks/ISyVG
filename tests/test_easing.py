import math

import pytest

from isyvg.easing import ease, sample_keys

ALL = ["linear", "ease_in_quad", "ease_out_quad", "ease_in_out_cubic", "step"]
RISING = ALL[:4]


@pytest.mark.parametrize("name", ALL)
def test_extremes(name):
    assert ease(name, 0) == 0
    assert ease(name, 1) == 1


@pytest.mark.parametrize("name", RISING)
def test_monotonic(name):
    vals = [ease(name, i / 200) for i in range(201)]
    assert all(b >= a for a, b in zip(vals, vals[1:]))


def test_step_only_at_one():
    assert all(ease("step", i / 100) == 0 for i in range(100))
    assert ease("step", 1.0) == 1


def test_deterministic():
    assert ease("ease_in_out_cubic", 0.3) == ease("ease_in_out_cubic", 0.3)


def test_linear_matches_interpolation():
    keys = [(0.0, 0.0), (1.0, 10.0), (3.0, 4.0)]
    for t in [0.0, 0.25, 1.0, 2.0, 2.75, 3.0]:
        if t <= 1.0:
            exp = 10.0 * t
        else:
            exp = 10.0 + (4.0 - 10.0) * (t - 1.0) / 2.0
        assert sample_keys(keys, t, ["linear", "linear"]) == pytest.approx(exp)


def test_clamp():
    keys = [(1.0, 2.0), (2.0, 5.0)]
    assert sample_keys(keys, -9, ["ease_in_quad"]) == 2.0
    assert sample_keys(keys, 9, ["ease_in_quad"]) == 5.0


def test_eased_segment():
    assert sample_keys([(0, 0), (1, 8)], 0.5, ["ease_in_quad"]) == 2.0
    assert sample_keys([(0, 0), (1, 8)], 0.5, ["step"]) == 0.0


def test_single_key():
    assert sample_keys([(0.0, 3.0)], 5.0, []) == 3.0


@pytest.mark.parametrize("bad", [-0.1, 1.1, math.nan, math.inf, -math.inf])
def test_bad_u(bad):
    with pytest.raises(ValueError):
        ease("linear", bad)


def test_bad_names():
    with pytest.raises(ValueError):
        ease("bogus", 0.5)
    with pytest.raises(ValueError):
        sample_keys([(0, 0), (1, 1)], 0.5, ["bogus"])


def test_bad_sample_args():
    with pytest.raises(ValueError):
        sample_keys([(0, 0), (1, 1)], 0.5, [])
    with pytest.raises(ValueError):
        sample_keys([(0, 0), (1, 1)], math.nan, ["linear"])
    with pytest.raises(ValueError):
        sample_keys([(1, 0), (0, 1)], 0.5, ["linear"])
