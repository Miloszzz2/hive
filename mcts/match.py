"""Play games and score a series.

A game ends when the rules say so, when both players pass on consecutive turns,
when the same position (see :func:`mcts.keys.repetition_key`) has appeared three
times, or when ``max_plies`` is reached. The ply cap is scored with the
heuristic: a clear lead becomes a win, and a small lead becomes a draw. The
threshold is :data:`CAP_MARGIN`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from game.pieces import Color
from game.state import GameState, Result

from mcts.bots import Bot
from mcts.eval import static_value
from mcts.keys import repetition_key

CAP_MARGIN = 0.12


@dataclass(frozen=True, slots=True)
class GameRecord:
    """One finished game, from White's point of view, plus why it stopped.

    ``moves`` is empty unless the game was played with ``record_moves``.
    ``reason`` is ``rules``, ``repetition``, ``passes``, or ``cap``.
    """

    result: Result
    reason: str
    plies: int
    moves: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SeriesResult:
    """Win/draw/loss for bot A, who plays White on even games and Black on odd ones.

    ``score`` is ``(wins + 0.5 * draws) / games``. The interval is a normal
    95% confidence interval on that score, from the sample variance of the
    per-game points. With fewer than two games the interval collapses to the score.
    """

    games: int
    wins_a: int
    draws: int
    wins_b: int
    score: float
    ci_low: float
    ci_high: float
    reasons: tuple[tuple[str, int], ...]


def play_game(
    white: Bot,
    black: Bot,
    *,
    state: GameState | None = None,
    max_plies: int = 160,
    record_moves: bool = False,
) -> GameRecord:
    """Play until the game ends or ``max_plies`` moves have been added.

    The starting ``state`` is mutated. Omit it to play from the opening.
    Two passes in a row, or three visits to one repetition key, are draws.
    Hitting ``max_plies`` is not a rules draw: :func:`_adjudicate` scores it
    with the heuristic (``reason="cap"``). ``record_moves`` keeps the UHP
    spelling of each ply on :attr:`GameRecord.moves`.
    """
    game = GameState() if state is None else state
    start_ply = game.ply
    start_hist = len(game.history)
    seen: dict[tuple[object, ...], int] = {}
    passes = 0

    def finish(result: Result, reason: str) -> GameRecord:
        moves = tuple(game.history[start_hist:]) if record_moves else ()
        return GameRecord(result, reason, game.ply - start_ply, moves)

    while game.ply - start_ply < max_plies and not game.is_terminal():
        key = repetition_key(game)
        seen[key] = seen.get(key, 0) + 1
        if seen[key] >= 3:
            return finish(Result.DRAW, "repetition")
        bot = white if game.color_to_move is Color.WHITE else black
        move = bot.choose(game)
        if move.is_pass:
            passes += 1
        else:
            passes = 0
        game.apply(move, record=record_moves)
        if passes >= 2:
            return finish(Result.DRAW, "passes")
        if game.is_terminal():
            result = game.result
            if result is None:
                result = Result.DRAW
            return finish(result, "rules")
    if game.is_terminal():
        result = game.result if game.result is not None else Result.DRAW
        return finish(result, "rules")
    return finish(_adjudicate(game), "cap")


def play_series(
    bot_a: Bot,
    bot_b: Bot,
    games: int,
    *,
    max_plies: int = 160,
    alternate: bool = True,
) -> SeriesResult:
    """``games`` matches. Bot A takes White on game 0, 2, 4, ... when alternating."""
    if games < 1:
        raise ValueError("games must be at least 1")
    wins_a = 0
    draws = 0
    wins_b = 0
    points: list[float] = []
    reasons: dict[str, int] = {}
    for index in range(games):
        a_is_white = (not alternate) or index % 2 == 0
        if a_is_white:
            record = play_game(bot_a, bot_b, max_plies=max_plies)
            point, bucket = _point_for_white(record.result, a_is_player=True)
        else:
            record = play_game(bot_b, bot_a, max_plies=max_plies)
            point, bucket = _point_for_white(record.result, a_is_player=False)
        points.append(point)
        if bucket == "a":
            wins_a += 1
        elif bucket == "b":
            wins_b += 1
        else:
            draws += 1
        reasons[record.reason] = reasons.get(record.reason, 0) + 1
    score, low, high = score_interval(points)
    ordered = tuple(sorted(reasons.items()))
    return SeriesResult(
        games=games,
        wins_a=wins_a,
        draws=draws,
        wins_b=wins_b,
        score=score,
        ci_low=low,
        ci_high=high,
        reasons=ordered,
    )


def _point_for_white(result: Result, *, a_is_player: bool) -> tuple[float, str]:
    """Return (point for A, bucket) given the White-relative result."""
    if result is Result.DRAW:
        return 0.5, "draw"
    white_won = result is Result.WHITE_WINS
    a_won = white_won if a_is_player else not white_won
    if a_won:
        return 1.0, "a"
    return 0.0, "b"


def _adjudicate(state: GameState) -> Result:
    """Heuristic result at the ply cap, from White's side of the board."""
    value = static_value(state)
    if state.color_to_move is Color.BLACK:
        value = -value
    if abs(value) < CAP_MARGIN:
        return Result.DRAW
    if value > 0:
        return Result.WHITE_WINS
    return Result.BLACK_WINS


def score_interval(points: list[float]) -> tuple[float, float, float]:
    count = len(points)
    mean = sum(points) / count
    if count < 2:
        return mean, mean, mean
    variance = sum((point - mean) ** 2 for point in points) / (count - 1)
    margin = 1.96 * math.sqrt(variance / count)
    return mean, mean - margin, mean + margin
