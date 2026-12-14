"""Load and check an experiment config.

The JSON file is the whole design: players, match list, seed, ply cap, and
the Elo prior. Match order is part of the seed, so reordering matches changes
the games.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

_TOP_KEYS = {
    "about",
    "bootstrap_samples",
    "elo_anchor",
    "elo_prior_sd",
    "matches",
    "max_plies",
    "players",
    "seed",
    "workers",
}
_PLAYER_KEYS = {
    "epsilon",
    "exploration",
    "iterations",
    "kind",
    "rollout_depth",
    "rollout_policy",
    "seconds",
}
_MATCH_KEYS = {"a", "b", "games", "id", "tags"}
_KINDS = {"random", "greedy", "mcts"}
_POLICIES = {"mixed", "random", "heuristic"}


@dataclass(frozen=True, slots=True)
class PlayerSpec:
    """One named bot. Non-MCTS bots ignore the search fields."""

    name: str
    kind: str
    seconds: float | None = None
    iterations: int | None = None
    exploration: float = 1.4
    rollout_depth: int = 4
    epsilon: float = 0.15
    rollout_policy: str = "mixed"


@dataclass(frozen=True, slots=True)
class MatchSpec:
    """``games`` games, colors alternating. Player A is White when the index is even."""

    id: str
    a: str
    b: str
    games: int
    tags: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ExperimentConfig:
    """A runnable experiment. ``sha256`` is the hash of the file bytes."""

    path: Path
    sha256: str
    about: str
    seed: int
    max_plies: int
    workers: int
    bootstrap_samples: int
    elo_prior_sd: float
    elo_anchor: str
    players: dict[str, PlayerSpec]
    matches: tuple[MatchSpec, ...]

    @property
    def player_order(self) -> tuple[str, ...]:
        return tuple(self.players)

    @property
    def match_order(self) -> tuple[str, ...]:
        return tuple(match.id for match in self.matches)


def load_config(path: Path) -> ExperimentConfig:
    """Read ``path`` and reject a config that would not play what it says."""
    raw_bytes = path.read_bytes()
    try:
        payload = json.loads(raw_bytes)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"{path}: the config must be a JSON object")
    data = _as_dict(payload)
    unknown = set(data) - _TOP_KEYS
    if unknown:
        raise ValueError(f"unknown config fields: {sorted(unknown)}")
    players = _players(_need(data, "players"))
    matches = _matches(_need(data, "matches"), players)
    anchor = _need_str(data, "elo_anchor")
    if anchor not in players:
        raise ValueError(f"elo_anchor {anchor!r} is not a player")
    prior = _need_float(data, "elo_prior_sd")
    if prior <= 0:
        raise ValueError("elo_prior_sd must be positive")
    samples = _need_int(data, "bootstrap_samples")
    if samples < 100:
        raise ValueError("bootstrap_samples must be at least 100")
    workers = _need_int(data, "workers")
    if workers < 1:
        raise ValueError("workers must be at least 1")
    max_plies = _need_int(data, "max_plies")
    if max_plies < 1:
        raise ValueError("max_plies must be at least 1")
    about = data.get("about", "")
    if not isinstance(about, str):
        raise ValueError("about must be a string")
    return ExperimentConfig(
        path=path,
        sha256=hashlib.sha256(raw_bytes).hexdigest(),
        about=about,
        seed=_need_int(data, "seed"),
        max_plies=max_plies,
        workers=workers,
        bootstrap_samples=samples,
        elo_prior_sd=prior,
        elo_anchor=anchor,
        players=players,
        matches=matches,
    )


def game_seed(base: int, match_ordinal: int, game_index: int) -> int:
    """Seed for White's bot. Black uses this plus 100_000.

    ``match_ordinal`` is the match's index in the config file, starting at 0.
    """
    return base + match_ordinal * 10_000 + game_index


def _players(value: object) -> dict[str, PlayerSpec]:
    data = _as_dict(value)
    if not data:
        raise ValueError("players is empty")
    specs: dict[str, PlayerSpec] = {}
    for name, raw in data.items():
        if not isinstance(name, str) or not name:
            raise ValueError("player names must be non-empty strings")
        fields = _as_dict(raw)
        unknown = set(fields) - _PLAYER_KEYS
        if unknown:
            raise ValueError(f"player {name}: unknown fields {sorted(unknown)}")
        kind = _need_str(fields, "kind")
        if kind not in _KINDS:
            raise ValueError(f"player {name}: kind must be random, greedy, or mcts")
        seconds = _opt_float(fields, "seconds")
        iterations = _opt_int(fields, "iterations")
        exploration = _opt_float(fields, "exploration")
        rollout_depth = _opt_int(fields, "rollout_depth")
        epsilon = _opt_float(fields, "epsilon")
        policy = fields.get("rollout_policy", "mixed")
        if not isinstance(policy, str) or policy not in _POLICIES:
            raise ValueError(f"player {name}: rollout_policy must be mixed, random, or heuristic")
        if kind == "mcts":
            if seconds is None and iterations is None:
                raise ValueError(f"player {name}: set seconds, iterations, or both")
            if seconds is not None and seconds <= 0:
                raise ValueError(f"player {name}: seconds must be positive")
            if iterations is not None and iterations < 1:
                raise ValueError(f"player {name}: iterations must be at least 1")
        elif seconds is not None or iterations is not None:
            raise ValueError(f"player {name}: only mcts bots take seconds or iterations")
        if exploration is not None and exploration < 0:
            raise ValueError(f"player {name}: exploration must be non-negative")
        depth = 4 if rollout_depth is None else rollout_depth
        if depth < 0:
            raise ValueError(f"player {name}: rollout_depth must be non-negative")
        chance = 0.15 if epsilon is None else epsilon
        if not 0.0 <= chance <= 1.0:
            raise ValueError(f"player {name}: epsilon must be between 0 and 1")
        specs[name] = PlayerSpec(
            name=name,
            kind=kind,
            seconds=seconds,
            iterations=iterations,
            exploration=1.4 if exploration is None else exploration,
            rollout_depth=depth,
            epsilon=chance,
            rollout_policy=policy,
        )
    return specs


def _matches(value: object, players: dict[str, PlayerSpec]) -> tuple[MatchSpec, ...]:
    if not isinstance(value, list) or not value:
        raise ValueError("matches must be a non-empty list")
    specs: list[MatchSpec] = []
    seen: set[str] = set()
    for raw in value:
        fields = _as_dict(raw)
        unknown = set(fields) - _MATCH_KEYS
        if unknown:
            raise ValueError(f"match has unknown fields {sorted(unknown)}")
        match_id = _need_str(fields, "id")
        if match_id in seen:
            raise ValueError(f"duplicate match id {match_id!r}")
        seen.add(match_id)
        a = _need_str(fields, "a")
        b = _need_str(fields, "b")
        if a not in players or b not in players:
            raise ValueError(f"match {match_id}: unknown player ({a!r} vs {b!r})")
        if a == b:
            raise ValueError(f"match {match_id}: a player cannot be matched with itself")
        games = _need_int(fields, "games")
        if games < 1:
            raise ValueError(f"match {match_id}: games must be at least 1")
        tags_raw = fields.get("tags", [])
        if not isinstance(tags_raw, list):
            raise ValueError(f"match {match_id}: tags must be a list of strings")
        tags = [tag for tag in tags_raw if isinstance(tag, str) and tag]
        if len(tags) != len(tags_raw):
            raise ValueError(f"match {match_id}: tags must be a list of strings")
        specs.append(MatchSpec(match_id, a, b, games, tuple(tags)))
    return tuple(specs)


def _as_dict(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    out: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise ValueError("JSON keys must be strings")
        out[key] = item
    return out


def _need(data: dict[str, object], key: str) -> object:
    if key not in data:
        raise ValueError(f"missing {key}")
    return data[key]


def _need_str(data: dict[str, object], key: str) -> str:
    value = _need(data, key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"{key} must be a non-empty string")
    return value


def _need_int(data: dict[str, object], key: str) -> int:
    value = _need(data, key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{key} must be an integer")
    return value


def _need_float(data: dict[str, object], key: str) -> float:
    value = _need(data, key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{key} must be a number")
    return float(value)


def _opt_int(data: dict[str, object], key: str) -> int | None:
    if key not in data or data[key] is None:
        return None
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{key} must be an integer")
    return value


def _opt_float(data: dict[str, object], key: str) -> float | None:
    if key not in data or data[key] is None:
        return None
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{key} must be a number")
    return float(value)
