"""Collapse ``games.jsonl`` into match scores and Elo ratings."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from experiments.elo import bootstrap_ratings, fit_ratings, same_score
from experiments.rows import GameRow
from experiments.stats import score_interval, stable_seed


@dataclass(frozen=True, slots=True)
class RunMeta:
    """What ``meta.json`` needs so a later plot does not depend on memory."""

    config_sha256: str
    about: str
    seed: int
    max_plies: int
    cap_margin: float
    allow_queen_first: bool
    engine: str
    algorithm: str
    elo_anchor: str
    elo_prior_sd: float
    bootstrap_samples: int
    player_order: tuple[str, ...]
    match_order: tuple[str, ...]
    hardware: str
    python: str
    workers: int
    started: str
    finished: str | None
    elapsed_seconds: float | None
    seed_formula: str
    colors: str


@dataclass(frozen=True, slots=True)
class MatchSummary:
    """One match, scored for player A. Colors already alternated inside it."""

    id: str
    tags: tuple[str, ...]
    player_a: str
    player_b: str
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
    games: int
    a_white_games: int
    wins_a: int
    draws: int
    wins_b: int
    score_a: float
    ci_low: float
    ci_high: float
    ci_method: str
    rules: int
    cap: int
    repetition: int
    passes: int
    mean_plies: float
    mean_elapsed_seconds: float
    mean_search_iterations_a: float | None
    search_moves_a: int
    instant_moves_a: int
    mean_search_iterations_b: float | None
    search_moves_b: int
    instant_moves_b: int


@dataclass(frozen=True, slots=True)
class PlayerSummary:
    """Elo is relative to the anchor, which is fixed at 0."""

    name: str
    kind: str
    elo: float
    elo_low: float
    elo_high: float
    elo_ci_collapsed: bool
    anchor: bool
    games: int
    wins: int
    draws: int
    losses: int
    mean_search_iterations: float | None
    search_moves: int


@dataclass(frozen=True, slots=True)
class Summary:
    """The numbers the report is allowed to quote."""

    hardware: str
    python: str
    workers: int
    seed: int
    max_plies: int
    cap_margin: float
    elo_anchor: str
    elo_prior_sd: float
    bootstrap_samples: int
    engine: str
    algorithm: str
    allow_queen_first: bool
    started: str
    finished: str | None
    elapsed_seconds: float | None
    games: int
    white_wins: int
    black_wins: int
    draws: int
    rules_games: int
    cap_games: int
    repetition_games: int
    passes_games: int
    rules_white_wins: int
    rules_black_wins: int
    rules_draws: int
    matches: tuple[MatchSummary, ...]
    players: tuple[PlayerSummary, ...]

    def to_json(self) -> dict[str, object]:
        return {
            "hardware": self.hardware,
            "python": self.python,
            "workers": self.workers,
            "seed": self.seed,
            "max_plies": self.max_plies,
            "cap_margin": self.cap_margin,
            "elo_anchor": self.elo_anchor,
            "elo_prior_sd": self.elo_prior_sd,
            "bootstrap_samples": self.bootstrap_samples,
            "engine": self.engine,
            "algorithm": self.algorithm,
            "allow_queen_first": self.allow_queen_first,
            "started": self.started,
            "finished": self.finished,
            "elapsed_seconds": self.elapsed_seconds,
            "games": self.games,
            "white_wins": self.white_wins,
            "black_wins": self.black_wins,
            "draws": self.draws,
            "rules_games": self.rules_games,
            "cap_games": self.cap_games,
            "repetition_games": self.repetition_games,
            "passes_games": self.passes_games,
            "rules_white_wins": self.rules_white_wins,
            "rules_black_wins": self.rules_black_wins,
            "rules_draws": self.rules_draws,
            "matches": [_match_json(match) for match in self.matches],
            "players": [_player_json(player) for player in self.players],
        }


def load_meta(path: Path) -> RunMeta:
    payload = json.loads(path.read_text(encoding="utf-8"))
    data = _dict(payload)
    return RunMeta(
        config_sha256=_str(data, "config_sha256"),
        about=_str(data, "about"),
        seed=_int(data, "seed"),
        max_plies=_int(data, "max_plies"),
        cap_margin=_float(data, "cap_margin"),
        allow_queen_first=_bool(data, "allow_queen_first"),
        engine=_str(data, "engine"),
        algorithm=_str(data, "algorithm"),
        elo_anchor=_str(data, "elo_anchor"),
        elo_prior_sd=_float(data, "elo_prior_sd"),
        bootstrap_samples=_int(data, "bootstrap_samples"),
        player_order=_str_tuple(data, "player_order"),
        match_order=_str_tuple(data, "match_order"),
        hardware=_str(data, "hardware"),
        python=_str(data, "python"),
        workers=_int(data, "workers"),
        started=_str(data, "started"),
        finished=_opt_str(data, "finished"),
        elapsed_seconds=_opt_float(data, "elapsed_seconds"),
        seed_formula=_str(data, "seed_formula"),
        colors=_str(data, "colors"),
    )


def build_summary(rows: list[GameRow], meta: RunMeta) -> Summary:
    """Score every match and fit Elo on the whole log."""
    if not rows:
        raise ValueError("no games to summarise")
    grouped: dict[str, list[GameRow]] = {}
    for row in rows:
        grouped.setdefault(row.match_id, []).append(row)
    order = [match_id for match_id in meta.match_order if match_id in grouped]
    for match_id in grouped:
        if match_id not in order:
            order.append(match_id)
    matches = tuple(_match_summary(grouped[match_id], meta) for match_id in order)
    players = _players(rows, meta)
    return Summary(
        hardware=meta.hardware,
        python=meta.python,
        workers=meta.workers,
        seed=meta.seed,
        max_plies=meta.max_plies,
        cap_margin=meta.cap_margin,
        elo_anchor=meta.elo_anchor,
        elo_prior_sd=meta.elo_prior_sd,
        bootstrap_samples=meta.bootstrap_samples,
        engine=meta.engine,
        algorithm=meta.algorithm,
        allow_queen_first=meta.allow_queen_first,
        started=meta.started,
        finished=meta.finished,
        elapsed_seconds=meta.elapsed_seconds,
        games=len(rows),
        white_wins=sum(1 for row in rows if row.result == "WhiteWins"),
        black_wins=sum(1 for row in rows if row.result == "BlackWins"),
        draws=sum(1 for row in rows if row.result == "Draw"),
        rules_games=sum(1 for row in rows if row.reason == "rules"),
        cap_games=sum(1 for row in rows if row.reason == "cap"),
        repetition_games=sum(1 for row in rows if row.reason == "repetition"),
        passes_games=sum(1 for row in rows if row.reason == "passes"),
        rules_white_wins=sum(
            1 for row in rows if row.result == "WhiteWins" and row.reason == "rules"
        ),
        rules_black_wins=sum(
            1 for row in rows if row.result == "BlackWins" and row.reason == "rules"
        ),
        rules_draws=sum(1 for row in rows if row.result == "Draw" and row.reason == "rules"),
        matches=matches,
        players=players,
    )


def _match_summary(rows: list[GameRow], meta: RunMeta) -> MatchSummary:
    ordered = sorted(rows, key=lambda row: row.game_index)
    first = ordered[0]
    scores = [row.score_a for row in ordered]
    mean, low, high, method = score_interval(
        scores,
        seed=stable_seed(meta.seed, first.match_id),
        samples=meta.bootstrap_samples,
    )
    wins_a = sum(1 for score in scores if score == 1.0)
    draws = sum(1 for score in scores if score == 0.5)
    wins_b = sum(1 for score in scores if score == 0.0)
    mean_a, search_a, instant_a = _iterations([row.iterations_a for row in ordered])
    mean_b, search_b, instant_b = _iterations([row.iterations_b for row in ordered])
    return MatchSummary(
        id=first.match_id,
        tags=first.tags,
        player_a=first.player_a,
        player_b=first.player_b,
        kind_a=first.kind_a,
        kind_b=first.kind_b,
        seconds_a=first.seconds_a,
        seconds_b=first.seconds_b,
        exploration_a=first.exploration_a,
        exploration_b=first.exploration_b,
        rollout_depth_a=first.rollout_depth_a,
        rollout_depth_b=first.rollout_depth_b,
        rollout_policy_a=first.rollout_policy_a,
        rollout_policy_b=first.rollout_policy_b,
        games=len(ordered),
        a_white_games=sum(1 for row in ordered if row.a_white),
        wins_a=wins_a,
        draws=draws,
        wins_b=wins_b,
        score_a=mean,
        ci_low=low,
        ci_high=high,
        ci_method=method,
        rules=sum(1 for row in ordered if row.reason == "rules"),
        cap=sum(1 for row in ordered if row.reason == "cap"),
        repetition=sum(1 for row in ordered if row.reason == "repetition"),
        passes=sum(1 for row in ordered if row.reason == "passes"),
        mean_plies=sum(row.plies for row in ordered) / len(ordered),
        mean_elapsed_seconds=sum(row.elapsed_seconds for row in ordered) / len(ordered),
        mean_search_iterations_a=mean_a,
        search_moves_a=search_a,
        instant_moves_a=instant_a,
        mean_search_iterations_b=mean_b,
        search_moves_b=search_b,
        instant_moves_b=instant_b,
    )


def _players(rows: list[GameRow], meta: RunMeta) -> tuple[PlayerSummary, ...]:
    names: list[str] = []
    for name in meta.player_order:
        if _played(rows, name):
            names.append(name)
    for row in rows:
        for name in (row.player_a, row.player_b):
            if name not in names:
                names.append(name)
    if meta.elo_anchor not in names:
        raise ValueError(f"Elo anchor {meta.elo_anchor!r} did not play")
    games = [(row.player_a, row.player_b, row.score_a) for row in rows]
    point = fit_ratings(games, names, meta.elo_anchor, meta.elo_prior_sd)
    intervals = bootstrap_ratings(
        games,
        names,
        meta.elo_anchor,
        meta.elo_prior_sd,
        samples=meta.bootstrap_samples,
        seed=stable_seed(meta.seed, "elo"),
    )
    summaries: list[PlayerSummary] = []
    for name in names:
        scores: list[float] = []
        for row in rows:
            score = _score_for(row, name)
            if score is not None:
                scores.append(score)
        low, high = intervals[name]
        collapsed = name != meta.elo_anchor and same_score(scores)
        kind = _kind(rows, name)
        mean, search_moves, _instant = _iterations(_iteration_lists(rows, name))
        summaries.append(
            PlayerSummary(
                name=name,
                kind=kind,
                elo=point[name],
                elo_low=min(low, point[name]),
                elo_high=max(high, point[name]),
                elo_ci_collapsed=collapsed,
                anchor=name == meta.elo_anchor,
                games=len(scores),
                wins=sum(1 for score in scores if score == 1.0),
                draws=sum(1 for score in scores if score == 0.5),
                losses=sum(1 for score in scores if score == 0.0),
                mean_search_iterations=mean,
                search_moves=search_moves,
            )
        )
    return tuple(summaries)


def _played(rows: list[GameRow], name: str) -> bool:
    return any(row.player_a == name or row.player_b == name for row in rows)


def _score_for(row: GameRow, name: str) -> float | None:
    if row.player_a == name:
        return row.score_a
    if row.player_b == name:
        return 1.0 - row.score_a
    return None


def _kind(rows: list[GameRow], name: str) -> str:
    for row in rows:
        if row.player_a == name:
            return row.kind_a
        if row.player_b == name:
            return row.kind_b
    raise ValueError(name)


def _iteration_lists(rows: list[GameRow], name: str) -> list[tuple[int, ...]]:
    lists: list[tuple[int, ...]] = []
    for row in rows:
        if row.player_a == name:
            lists.append(row.iterations_a)
        elif row.player_b == name:
            lists.append(row.iterations_b)
    return lists


def _iterations(groups: list[tuple[int, ...]]) -> tuple[float | None, int, int]:
    """Mean of iterations that actually searched, plus search-move and instant counts."""
    total = 0
    searched = 0
    instant = 0
    for group in groups:
        for value in group:
            if value > 0:
                total += value
                searched += 1
            else:
                instant += 1
    if searched == 0:
        return None, 0, instant
    return total / searched, searched, instant


def _match_json(match: MatchSummary) -> dict[str, object]:
    return {
        "id": match.id,
        "tags": list(match.tags),
        "player_a": match.player_a,
        "player_b": match.player_b,
        "kind_a": match.kind_a,
        "kind_b": match.kind_b,
        "seconds_a": match.seconds_a,
        "seconds_b": match.seconds_b,
        "exploration_a": match.exploration_a,
        "exploration_b": match.exploration_b,
        "rollout_depth_a": match.rollout_depth_a,
        "rollout_depth_b": match.rollout_depth_b,
        "rollout_policy_a": match.rollout_policy_a,
        "rollout_policy_b": match.rollout_policy_b,
        "games": match.games,
        "a_white_games": match.a_white_games,
        "wins_a": match.wins_a,
        "draws": match.draws,
        "wins_b": match.wins_b,
        "score_a": match.score_a,
        "ci_low": match.ci_low,
        "ci_high": match.ci_high,
        "ci_method": match.ci_method,
        "rules": match.rules,
        "cap": match.cap,
        "repetition": match.repetition,
        "passes": match.passes,
        "mean_plies": match.mean_plies,
        "mean_elapsed_seconds": match.mean_elapsed_seconds,
        "mean_search_iterations_a": match.mean_search_iterations_a,
        "search_moves_a": match.search_moves_a,
        "instant_moves_a": match.instant_moves_a,
        "mean_search_iterations_b": match.mean_search_iterations_b,
        "search_moves_b": match.search_moves_b,
        "instant_moves_b": match.instant_moves_b,
    }


def _player_json(player: PlayerSummary) -> dict[str, object]:
    return {
        "name": player.name,
        "kind": player.kind,
        "elo": player.elo,
        "elo_low": player.elo_low,
        "elo_high": player.elo_high,
        "elo_ci_collapsed": player.elo_ci_collapsed,
        "anchor": player.anchor,
        "games": player.games,
        "wins": player.wins,
        "draws": player.draws,
        "losses": player.losses,
        "mean_search_iterations": player.mean_search_iterations,
        "search_moves": player.search_moves,
    }


def _dict(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError("meta.json must be an object")
    out: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise ValueError("meta.json keys must be strings")
        out[key] = item
    return out


def _need(data: dict[str, object], key: str) -> object:
    if key not in data:
        raise ValueError(f"meta.json missing {key}")
    return data[key]


def _str(data: dict[str, object], key: str) -> str:
    value = _need(data, key)
    if not isinstance(value, str):
        raise ValueError(f"meta.json {key} must be a string")
    return value


def _opt_str(data: dict[str, object], key: str) -> str | None:
    value = _need(data, key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"meta.json {key} must be a string or null")
    return value


def _int(data: dict[str, object], key: str) -> int:
    value = _need(data, key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"meta.json {key} must be an integer")
    return value


def _float(data: dict[str, object], key: str) -> float:
    value = _need(data, key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"meta.json {key} must be a number")
    return float(value)


def _opt_float(data: dict[str, object], key: str) -> float | None:
    value = _need(data, key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"meta.json {key} must be a number or null")
    return float(value)


def _bool(data: dict[str, object], key: str) -> bool:
    value = _need(data, key)
    if not isinstance(value, bool):
        raise ValueError(f"meta.json {key} must be a boolean")
    return value


def _str_tuple(data: dict[str, object], key: str) -> tuple[str, ...]:
    value = _need(data, key)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"meta.json {key} must be a list of strings")
    return tuple(value)
