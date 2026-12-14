"""Bradley-Terry Elo with a prior, plus a bootstrap interval.

Greedy (or whichever player is the anchor) is fixed at 0. Every other rating
is pulled toward 0 by a normal prior. That stops an undefeated bot from getting
an infinite rating. The prior is weak when results are mixed and visible when
a bot never loses or never wins. Ratings use the usual 400-point scale.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

_K = math.log(10.0) / 400.0


def fit_ratings(
    games: Sequence[tuple[str, str, float]],
    players: Sequence[str],
    anchor: str,
    prior_sd: float,
) -> dict[str, float]:
    """MAP ratings. ``games`` are ``(player_a, player_b, score_for_a)``."""
    if prior_sd <= 0:
        raise ValueError("prior_sd must be positive")
    if anchor not in players:
        raise ValueError(f"anchor {anchor!r} is not in the player list")
    grouped: dict[str, list[tuple[str, float]]] = {name: [] for name in players}
    for name_a, name_b, score_a in games:
        if name_a not in grouped or name_b not in grouped:
            raise ValueError(f"game mentions an unknown player ({name_a!r} vs {name_b!r})")
        grouped[name_a].append((name_b, score_a))
        grouped[name_b].append((name_a, 1.0 - score_a))
    ratings = {name: 0.0 for name in players}
    sigma2 = prior_sd * prior_sd
    for _ in range(40):
        delta = 0.0
        for name in players:
            if name == anchor:
                continue
            rating = ratings[name]
            grad = rating / sigma2
            hess = 1.0 / sigma2
            for opponent, score in grouped[name]:
                prob = _expected(rating, ratings[opponent])
                grad += _K * (prob - score)
                hess += _K * _K * prob * (1.0 - prob)
            updated = rating - grad / hess
            if updated > 1500.0:
                updated = 1500.0
            elif updated < -1500.0:
                updated = -1500.0
            delta = max(delta, abs(updated - rating))
            ratings[name] = updated
        if delta < 0.05:
            break
    ratings[anchor] = 0.0
    return ratings


def bootstrap_ratings(
    games: Sequence[tuple[str, str, float]],
    players: Sequence[str],
    anchor: str,
    prior_sd: float,
    *,
    samples: int,
    seed: int,
) -> dict[str, tuple[float, float]]:
    """Percentile bootstrap of :func:`fit_ratings`. The anchor stays at 0."""
    if samples < 100:
        raise ValueError("samples must be at least 100")
    if not games:
        return {name: (0.0, 0.0) for name in players}
    rng = np.random.default_rng(seed)
    count = len(games)
    collected = {name: np.empty(samples, dtype=float) for name in players}
    for sample in range(samples):
        chosen = rng.integers(0, count, size=count)
        resampled = [games[int(index)] for index in chosen]
        ratings = fit_ratings(resampled, players, anchor, prior_sd)
        for name in players:
            collected[name][sample] = ratings[name]
    intervals: dict[str, tuple[float, float]] = {}
    for name, values in collected.items():
        quantiles = np.quantile(values, [0.025, 0.975])
        intervals[name] = (float(quantiles[0]), float(quantiles[1]))
    intervals[anchor] = (0.0, 0.0)
    return intervals


def same_score(scores: Sequence[float]) -> bool:
    """True when a bootstrap of these scores cannot move."""
    if len(scores) < 2:
        return True
    return max(scores) - min(scores) < 1e-9


def _expected(rating: float, opponent: float) -> float:
    exponent = (opponent - rating) / 400.0
    if exponent > 20.0:
        return 0.0
    if exponent < -20.0:
        return 1.0
    return 1.0 / (1.0 + math.pow(10.0, exponent))
