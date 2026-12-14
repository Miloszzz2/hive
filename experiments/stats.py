"""Score intervals for a match.

The usual interval is a percentile bootstrap of the mean score (win = 1,
draw = 0.5, loss = 0). When every game has the same score the bootstrap has
no width, which hides the uncertainty, so that case uses the Wilson interval
on that score instead. Both stay inside 0 and 1.
"""

from __future__ import annotations

import hashlib
import math
from typing import Literal

import numpy as np

IntervalMethod = Literal["bootstrap", "wilson"]


def score_interval(
    scores: list[float],
    *,
    seed: int,
    samples: int = 2000,
) -> tuple[float, float, float, IntervalMethod]:
    """Return ``(mean, low, high, method)`` for a 95% interval."""
    if not scores:
        raise ValueError("no games")
    if samples < 100:
        raise ValueError("samples must be at least 100")
    total = float(sum(scores))
    count = len(scores)
    mean = total / count
    if max(scores) - min(scores) < 1e-12:
        low, high = wilson(mean, count)
        return mean, low, high, "wilson"
    array = np.asarray(scores, dtype=float)
    rng = np.random.default_rng(seed)
    drawn = rng.integers(0, count, size=(samples, count))
    means = array[drawn].mean(axis=1)
    quantiles = np.quantile(means, [0.025, 0.975])
    low = min(float(quantiles[0]), mean)
    high = max(float(quantiles[1]), mean)
    return mean, low, high, "bootstrap"


def wilson(proportion: float, count: int, *, z: float = 1.96) -> tuple[float, float]:
    """Wilson interval for a proportion in ``[0, 1]``."""
    if count < 1:
        raise ValueError("count must be at least 1")
    if not 0.0 <= proportion <= 1.0:
        raise ValueError("proportion must be between 0 and 1")
    z2 = z * z
    denom = 1.0 + z2 / count
    center = (proportion + z2 / (2.0 * count)) / denom
    margin = z * math.sqrt(proportion * (1.0 - proportion) / count + z2 / (4.0 * count * count))
    margin /= denom
    low = max(0.0, center - margin)
    high = min(1.0, center + margin)
    # A perfect record is exactly 0 or 1; float noise was leaving 0.9999999999999999.
    if low < 1e-12:
        low = 0.0
    if high > 1.0 - 1e-12:
        high = 1.0
    return low, high


def stable_seed(base: int, text: str) -> int:
    """A process-independent seed from ``base`` and a label."""
    digest = hashlib.sha256(f"{base}:{text}".encode()).digest()
    return int.from_bytes(digest[:8], "little") % (2**31 - 1)
