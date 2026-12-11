"""Deterministic easing curves and keyframe sampling (no clock, no randomness)."""
from __future__ import annotations

import math


def _linear(u: float) -> float:
    return u


def _in_quad(u: float) -> float:
    return u * u


def _out_quad(u: float) -> float:
    return u * (2.0 - u)


def _in_out_cubic(u: float) -> float:
    if u < 0.5:
        return 4.0 * u * u * u
    w = -2.0 * u + 2.0
    return 1.0 - w * w * w / 2.0


def _step(u: float) -> float:
    return 1.0 if u >= 1.0 else 0.0


_CURVES = {
    "linear": _linear,
    "ease_in_quad": _in_quad,
    "ease_out_quad": _out_quad,
    "ease_in_out_cubic": _in_out_cubic,
    "step": _step,
}


def ease(name: str, u: float) -> float:
    """Map u in [0,1] to eased progress in [0,1]."""
    fn = _CURVES.get(name) if isinstance(name, str) else None
    if fn is None:
        raise ValueError(f"unknown easing: {name!r}")
    if isinstance(u, bool) or not isinstance(u, (int, float)) or not math.isfinite(u):
        raise ValueError(f"u must be a finite number: {u!r}")
    if not 0.0 <= u <= 1.0:
        raise ValueError(f"u out of [0,1]: {u!r}")
    return fn(float(u))


def sample_keys(keys: list[tuple[float, float]], t: float,
                easings: list[str]) -> float:
    """Sample sorted (t, value) keys at t; easings[i] shapes segment i."""
    if not keys:
        raise ValueError("keys must not be empty")
    if len(easings) != len(keys) - 1:
        raise ValueError("need exactly one easing per segment")
    if not math.isfinite(t):
        raise ValueError(f"t must be finite: {t!r}")
    for name in easings:
        if name not in _CURVES:
            raise ValueError(f"unknown easing: {name!r}")
    if any(b[0] < a[0] for a, b in zip(keys, keys[1:])):
        raise ValueError("keys must be sorted by t")
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    for i, ((t0, v0), (t1, v1)) in enumerate(zip(keys, keys[1:])):
        if t0 <= t <= t1:
            u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return v0 + (v1 - v0) * ease(easings[i], u)
    return keys[-1][1]
