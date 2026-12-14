"""Play the matches in a config and append them to ``games.jsonl``.

Each game builds new bots. The fast bot's clock is wall time, so the same
config on a faster machine searches more iterations. The row stores the
iteration counts. Seeds fix the rollout dice for a given iteration count;
they do not make a time limit bit-identical across machines.

Colors alternate inside a match. Player A takes White on even game indexes.
"""

from __future__ import annotations

import csv
import json
import multiprocessing
import platform
import time
from collections.abc import Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from game.moves import Move
from game.pieces import Color
from game.state import GameState, Result
from mcts.bench import describe_hardware
from mcts.bots import Bot, GreedyBot, MCTSBot, RandomBot
from mcts.fastsearch import RolloutPolicy
from mcts.match import CAP_MARGIN, play_game

from experiments.config import ExperimentConfig, PlayerSpec, game_seed
from experiments.rows import GameRow, load_jsonl, write_jsonl


@dataclass(frozen=True, slots=True)
class Job:
    """One game, already assigned a color and a seed."""

    game_id: str
    match_id: str
    tags: tuple[str, ...]
    game_index: int
    seed: int
    player_a: PlayerSpec
    player_b: PlayerSpec
    a_is_white: bool
    max_plies: int


class _Counting:
    """Record how many iterations each decision spent, when the bot searches."""

    def __init__(self, inner: Bot, *, timed: bool) -> None:
        self.inner = inner
        self.timed = timed
        self.iterations: list[int] = []

    def choose(self, state: GameState) -> Move:
        move = self.inner.choose(state)
        if self.timed:
            result = getattr(self.inner, "last_result", None)
            count = 0 if result is None else int(result.iterations)
            self.iterations.append(count)
        return move


def make_bot(spec: PlayerSpec, seed: int) -> Bot:
    """Build the bot described by ``spec``. ``seed`` is per game and per seat."""
    if spec.kind == "random":
        return RandomBot(seed=seed)
    if spec.kind == "greedy":
        return GreedyBot()
    if spec.kind != "mcts":
        raise ValueError(f"unknown bot kind {spec.kind!r}")
    return MCTSBot(
        iterations=spec.iterations,
        time_limit=spec.seconds,
        exploration=spec.exploration,
        seed=seed,
        rollout_depth=spec.rollout_depth,
        epsilon=spec.epsilon,
        rollout_policy=_policy(spec.rollout_policy),
        engine="fast",
        algorithm="puct",
    )


def _policy(name: str) -> RolloutPolicy:
    if name == "mixed":
        return "mixed"
    if name == "random":
        return "random"
    if name == "heuristic":
        return "heuristic"
    raise ValueError(f"rollout_policy must be mixed, random, or heuristic, not {name!r}")


def jobs_for(
    config: ExperimentConfig,
    *,
    only: set[str] | None = None,
) -> list[Job]:
    """Every game the config asks for, in file order."""
    planned: list[Job] = []
    for ordinal, match in enumerate(config.matches):
        if only is not None and match.id not in only:
            continue
        player_a = config.players[match.a]
        player_b = config.players[match.b]
        for index in range(match.games):
            planned.append(
                Job(
                    game_id=f"{match.id}:{index}",
                    match_id=match.id,
                    tags=match.tags,
                    game_index=index,
                    seed=game_seed(config.seed, ordinal, index),
                    player_a=player_a,
                    player_b=player_b,
                    a_is_white=index % 2 == 0,
                    max_plies=config.max_plies,
                )
            )
    return planned


def run_job(job: Job) -> GameRow:
    """Play one game. Safe to call in a worker process."""
    bot_a = _Counting(make_bot(job.player_a, job.seed), timed=job.player_a.kind == "mcts")
    bot_b = _Counting(
        make_bot(job.player_b, job.seed + 100_000),
        timed=job.player_b.kind == "mcts",
    )
    if job.a_is_white:
        white: Bot = bot_a
        black: Bot = bot_b
    else:
        white = bot_b
        black = bot_a
    started = time.perf_counter()
    record = play_game(white, black, max_plies=job.max_plies, record_moves=True)
    elapsed = time.perf_counter() - started
    white_ring, black_ring = _final_rings(record.moves)
    if record.result is Result.DRAW:
        score = 0.5
    elif record.result is Result.WHITE_WINS:
        score = 1.0 if job.a_is_white else 0.0
    else:
        score = 0.0 if job.a_is_white else 1.0
    return GameRow(
        game_id=job.game_id,
        match_id=job.match_id,
        tags=job.tags,
        game_index=job.game_index,
        seed=job.seed,
        player_a=job.player_a.name,
        player_b=job.player_b.name,
        a_white=job.a_is_white,
        result=record.result.value,
        score_a=score,
        reason=record.reason,
        plies=record.plies,
        white_ring=white_ring,
        black_ring=black_ring,
        moves=record.moves,
        iterations_a=tuple(bot_a.iterations),
        iterations_b=tuple(bot_b.iterations),
        elapsed_seconds=elapsed,
        kind_a=job.player_a.kind,
        kind_b=job.player_b.kind,
        seconds_a=_search_seconds(job.player_a),
        seconds_b=_search_seconds(job.player_b),
        exploration_a=_search_exploration(job.player_a),
        exploration_b=_search_exploration(job.player_b),
        rollout_depth_a=_search_depth(job.player_a),
        rollout_depth_b=_search_depth(job.player_b),
        rollout_policy_a=_search_policy(job.player_a),
        rollout_policy_b=_search_policy(job.player_b),
        epsilon_a=_search_epsilon(job.player_a),
        epsilon_b=_search_epsilon(job.player_b),
        allow_queen_first=True,
    )


def play_config(
    config: ExperimentConfig,
    out: Path,
    *,
    workers: int | None = None,
    fresh: bool = False,
    only: set[str] | None = None,
) -> Path:
    """Play missing games into ``out / games.jsonl`` and return that path.

    A config whose bytes differ from the ``meta.json`` already in ``out`` is
    refused, unless ``fresh`` deletes the previous results first.
    """
    out.mkdir(parents=True, exist_ok=True)
    pool = config.workers if workers is None else workers
    if pool < 1:
        raise ValueError("workers must be at least 1")
    meta_path = out / "meta.json"
    jsonl_path = out / "games.jsonl"
    if fresh:
        _clear(out)
    elif meta_path.exists():
        previous = json.loads(meta_path.read_text(encoding="utf-8"))
        if not isinstance(previous, dict) or previous.get("config_sha256") != config.sha256:
            raise ValueError(
                f"{out} was produced by a different config. Pass --fresh to replace it."
            )
    elif jsonl_path.exists():
        raise ValueError(f"{jsonl_path} has no meta.json. Pass --fresh.")
    started = datetime.now(UTC)
    existing = load_jsonl(jsonl_path)
    done = {row.game_id for row in existing}
    pending = [job for job in jobs_for(config, only=only) if job.game_id not in done]
    _write_meta(
        meta_path,
        config,
        workers=pool,
        started=_preserve_started(meta_path, started),
        finished=None,
        elapsed_seconds=None,
        games_total=len(existing),
    )
    (out / "config.json").write_bytes(config.path.read_bytes())
    print(
        f"playing {len(pending)} games ({len(done)} already on disk), {pool} workers",
        flush=True,
    )
    clock = time.perf_counter()
    for row in _play(pending, pool):
        write_jsonl(jsonl_path, row)
        done.add(row.game_id)
        print(
            f"[{len(done)}] {row.game_id} {row.player_a} vs {row.player_b} "
            f"{row.result} {row.reason} {row.plies} plies in {row.elapsed_seconds:.1f}s",
            flush=True,
        )
    elapsed = time.perf_counter() - clock
    rows = load_jsonl(jsonl_path)
    _write_games_csv(out / "games.csv", rows)
    _write_meta(
        meta_path,
        config,
        workers=pool,
        started=_preserve_started(meta_path, started),
        finished=datetime.now(UTC),
        elapsed_seconds=elapsed,
        games_total=len(rows),
    )
    print(f"wrote {len(rows)} games to {jsonl_path} in {elapsed:.1f}s", flush=True)
    return jsonl_path


def _play(pending: list[Job], workers: int) -> Iterator[GameRow]:
    if not pending:
        return
    if workers == 1:
        for job in pending:
            yield run_job(job)
        return
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=workers, mp_context=context) as pool:
        futures = [pool.submit(run_job, job) for job in pending]
        for future in as_completed(futures):
            yield future.result()


def _final_rings(moves: tuple[str, ...]) -> tuple[int | None, int | None]:
    state = GameState()
    for text in moves:
        state.play(text)
    return _ring(state, Color.WHITE), _ring(state, Color.BLACK)


def _ring(state: GameState, color: Color) -> int | None:
    """Occupied neighbours of the queen, or None when she is still in hand."""
    pos = state.queen_position(color)
    if pos is None:
        return None
    cells = state.board.cells
    return sum(1 for neighbor in pos.get_neighbors() if neighbor in cells)


def _search_seconds(spec: PlayerSpec) -> float | None:
    return spec.seconds if spec.kind == "mcts" else None


def _search_exploration(spec: PlayerSpec) -> float | None:
    return spec.exploration if spec.kind == "mcts" else None


def _search_depth(spec: PlayerSpec) -> int | None:
    return spec.rollout_depth if spec.kind == "mcts" else None


def _search_policy(spec: PlayerSpec) -> str | None:
    return spec.rollout_policy if spec.kind == "mcts" else None


def _search_epsilon(spec: PlayerSpec) -> float | None:
    return spec.epsilon if spec.kind == "mcts" else None


def _clear(out: Path) -> None:
    names = ("games.jsonl", "games.csv", "summary.json", "meta.json", "traces.md", "config.json")
    for name in names:
        path = out / name
        if path.exists():
            path.unlink()
    figures = out / "figures"
    if figures.exists():
        for path in figures.glob("*.png"):
            path.unlink()


def _preserve_started(meta_path: Path, fallback: datetime) -> datetime:
    if not meta_path.exists():
        return fallback
    payload = json.loads(meta_path.read_text(encoding="utf-8"))
    if isinstance(payload, dict) and isinstance(payload.get("started"), str):
        return datetime.fromisoformat(payload["started"])
    return fallback


def _write_meta(
    path: Path,
    config: ExperimentConfig,
    *,
    workers: int,
    started: datetime,
    finished: datetime | None,
    elapsed_seconds: float | None,
    games_total: int,
) -> None:
    payload: dict[str, object] = {
        "config_sha256": config.sha256,
        "config_path": str(config.path),
        "about": config.about,
        "seed": config.seed,
        "max_plies": config.max_plies,
        "cap_margin": CAP_MARGIN,
        "allow_queen_first": True,
        "engine": "fast",
        "algorithm": "puct",
        "elo_anchor": config.elo_anchor,
        "elo_prior_sd": config.elo_prior_sd,
        "bootstrap_samples": config.bootstrap_samples,
        "player_order": list(config.player_order),
        "match_order": list(config.match_order),
        "hardware": describe_hardware(),
        "python": platform.python_version(),
        "workers": workers,
        "started": started.isoformat(),
        "finished": None if finished is None else finished.isoformat(),
        "elapsed_seconds": elapsed_seconds,
        "games_total": games_total,
        "seed_formula": "white = seed + match_ordinal * 10000 + game_index; black = white + 100000",
        "colors": "player A is White on even game indexes",
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_games_csv(path: Path, rows: Iterable[GameRow]) -> None:
    fields = [
        "game_id",
        "match_id",
        "tags",
        "game_index",
        "seed",
        "player_a",
        "player_b",
        "a_white",
        "result",
        "score_a",
        "reason",
        "plies",
        "white_ring",
        "black_ring",
        "elapsed_seconds",
        "kind_a",
        "kind_b",
        "seconds_a",
        "seconds_b",
        "exploration_a",
        "exploration_b",
        "rollout_depth_a",
        "rollout_depth_b",
        "rollout_policy_a",
        "rollout_policy_b",
        "epsilon_a",
        "epsilon_b",
        "search_iterations_a",
        "search_iterations_b",
        "moves",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "game_id": row.game_id,
                    "match_id": row.match_id,
                    "tags": "|".join(row.tags),
                    "game_index": row.game_index,
                    "seed": row.seed,
                    "player_a": row.player_a,
                    "player_b": row.player_b,
                    "a_white": row.a_white,
                    "result": row.result,
                    "score_a": row.score_a,
                    "reason": row.reason,
                    "plies": row.plies,
                    "white_ring": "" if row.white_ring is None else row.white_ring,
                    "black_ring": "" if row.black_ring is None else row.black_ring,
                    "elapsed_seconds": f"{row.elapsed_seconds:.3f}",
                    "kind_a": row.kind_a,
                    "kind_b": row.kind_b,
                    "seconds_a": _blank(row.seconds_a),
                    "seconds_b": _blank(row.seconds_b),
                    "exploration_a": _blank(row.exploration_a),
                    "exploration_b": _blank(row.exploration_b),
                    "rollout_depth_a": _blank(row.rollout_depth_a),
                    "rollout_depth_b": _blank(row.rollout_depth_b),
                    "rollout_policy_a": row.rollout_policy_a or "",
                    "rollout_policy_b": row.rollout_policy_b or "",
                    "epsilon_a": _blank(row.epsilon_a),
                    "epsilon_b": _blank(row.epsilon_b),
                    "search_iterations_a": _mean_positive(row.iterations_a),
                    "search_iterations_b": _mean_positive(row.iterations_b),
                    "moves": ";".join(row.moves),
                }
            )


def _blank(value: float | int | None) -> str:
    if value is None:
        return ""
    return str(value)


def _mean_positive(values: tuple[int, ...]) -> str:
    positive = [value for value in values if value > 0]
    if not positive:
        return ""
    return f"{sum(positive) / len(positive):.1f}"
