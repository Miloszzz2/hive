"""One played game, as stored in ``games.jsonl``."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import cast


@dataclass(frozen=True, slots=True)
class GameRow:
    """A finished game from player A's point of view.

    ``result`` is the adjudicated result (White's name on it). ``reason`` says
    whether the rules ended it or the ply cap did. ``iterations_a`` is empty
    for a bot that does not search, and a 0 marks an immediate tactical move
    the search did not spend iterations on.
    """

    game_id: str
    match_id: str
    tags: tuple[str, ...]
    game_index: int
    seed: int
    player_a: str
    player_b: str
    a_white: bool
    result: str
    score_a: float
    reason: str
    plies: int
    white_ring: int | None
    black_ring: int | None
    moves: tuple[str, ...]
    iterations_a: tuple[int, ...]
    iterations_b: tuple[int, ...]
    elapsed_seconds: float
    kind_a: str
    kind_b: str
    seconds_a: float | None
    seconds_b: float | None
    exploration_a: float | None
    exploration_b: float | None
    rollout_depth_a: int | None
    rollout_depth_b: int | None
    rollout_policy_a: str | None
    rollout_policy_b: str | None
    epsilon_a: float | None
    epsilon_b: float | None
    allow_queen_first: bool

    def to_json(self) -> dict[str, object]:
        return cast(dict[str, object], asdict(self))


def write_jsonl(path: Path, row: GameRow) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row.to_json()) + "\n")
        handle.flush()


def load_jsonl(path: Path) -> list[GameRow]:
    """Load rows. A truncated final line is dropped so a killed run can resume."""
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    rows: list[GameRow] = []
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            if index == len(lines) - 1:
                continue
            raise
        rows.append(game_row_from_json(payload))
    return rows


def game_row_from_json(payload: object) -> GameRow:
    data = _dict(payload)
    return GameRow(
        game_id=_str(data, "game_id"),
        match_id=_str(data, "match_id"),
        tags=_str_tuple(data, "tags"),
        game_index=_int(data, "game_index"),
        seed=_int(data, "seed"),
        player_a=_str(data, "player_a"),
        player_b=_str(data, "player_b"),
        a_white=_bool(data, "a_white"),
        result=_str(data, "result"),
        score_a=_float(data, "score_a"),
        reason=_str(data, "reason"),
        plies=_int(data, "plies"),
        white_ring=_opt_int(data, "white_ring"),
        black_ring=_opt_int(data, "black_ring"),
        moves=_str_tuple(data, "moves"),
        iterations_a=_int_tuple(data, "iterations_a"),
        iterations_b=_int_tuple(data, "iterations_b"),
        elapsed_seconds=_float(data, "elapsed_seconds"),
        kind_a=_str(data, "kind_a"),
        kind_b=_str(data, "kind_b"),
        seconds_a=_opt_float(data, "seconds_a"),
        seconds_b=_opt_float(data, "seconds_b"),
        exploration_a=_opt_float(data, "exploration_a"),
        exploration_b=_opt_float(data, "exploration_b"),
        rollout_depth_a=_opt_int(data, "rollout_depth_a"),
        rollout_depth_b=_opt_int(data, "rollout_depth_b"),
        rollout_policy_a=_opt_str(data, "rollout_policy_a"),
        rollout_policy_b=_opt_str(data, "rollout_policy_b"),
        epsilon_a=_opt_float(data, "epsilon_a"),
        epsilon_b=_opt_float(data, "epsilon_b"),
        allow_queen_first=_bool(data, "allow_queen_first"),
    )


def _dict(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError("game row is not a JSON object")
    out: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise ValueError("game row keys must be strings")
        out[key] = item
    return out


def _need(data: dict[str, object], key: str) -> object:
    if key not in data:
        raise ValueError(f"game row missing {key}")
    return data[key]


def _str(data: dict[str, object], key: str) -> str:
    value = _need(data, key)
    if not isinstance(value, str):
        raise ValueError(f"{key} must be a string")
    return value


def _opt_str(data: dict[str, object], key: str) -> str | None:
    value = _need(data, key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{key} must be a string or null")
    return value


def _bool(data: dict[str, object], key: str) -> bool:
    value = _need(data, key)
    if not isinstance(value, bool):
        raise ValueError(f"{key} must be a boolean")
    return value


def _int(data: dict[str, object], key: str) -> int:
    value = _need(data, key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{key} must be an integer")
    return value


def _opt_int(data: dict[str, object], key: str) -> int | None:
    value = _need(data, key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{key} must be an integer or null")
    return value


def _float(data: dict[str, object], key: str) -> float:
    value = _need(data, key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{key} must be a number")
    return float(value)


def _opt_float(data: dict[str, object], key: str) -> float | None:
    value = _need(data, key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{key} must be a number or null")
    return float(value)


def _str_tuple(data: dict[str, object], key: str) -> tuple[str, ...]:
    value = _need(data, key)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{key} must be a list of strings")
    return tuple(value)


def _int_tuple(data: dict[str, object], key: str) -> tuple[int, ...]:
    value = _need(data, key)
    if not isinstance(value, list):
        raise ValueError(f"{key} must be a list of integers")
    numbers: list[int] = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, int):
            raise ValueError(f"{key} must be a list of integers")
        numbers.append(item)
    return tuple(numbers)
