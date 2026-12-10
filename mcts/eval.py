"""Pluggable position evaluation.

Stage 4's network should implement :class:`Evaluator`: one call returns a value
for the side to move and a prior for every legal move. :class:`HeuristicEvaluator`
does that with a hand-written score and, by default, uniform priors. Uniform
priors make PUCT fall back to an exploration term that does not prefer one
move before it has been tried; UCT ignores priors entirely.

The value is in ``[-1, 1]`` from the point of view of the player about to move.
Terminal positions use the real outcome. Non-terminal scores stay inside
``[-0.95, 0.95]`` so a heuristic lead is not stored as a proven win.
"""

from __future__ import annotations

import math
from typing import Protocol

from game.moves import Move
from game.pieces import Bug, Color
from game.rules import articulation_hexes
from game.state import GameState


class Evaluation:
    """Value and move priors for one position."""

    __slots__ = ("priors", "value")

    def __init__(self, value: float, priors: tuple[float, ...]) -> None:
        self.value = value
        self.priors = priors


class Evaluator(Protocol):
    """What a rollout cutoff and a PUCT prior both ask for.

    ``moves`` is the legal list the caller already generated, in the same order
    the priors must follow. An empty list means "I do not have them"; the
    heuristic then counts mobility itself.
    """

    def evaluate(self, state: GameState, moves: list[Move]) -> Evaluation:
        """Return a side-to-move value and one prior per move."""
        ...


class HeuristicEvaluator:
    """Queen safety, stacks on queens, pins, and how many moves you have.

    Priors are uniform unless ``shaped_priors`` is set. Shaped priors are a
    cheap stand-in for a policy head: they up-weight moves that the same
    heuristic likes one ply later, and they are off by default because a
    random rollout should not depend on them.
    """

    def __init__(self, *, shaped_priors: bool = False) -> None:
        self.shaped_priors = shaped_priors

    def evaluate(self, state: GameState, moves: list[Move]) -> Evaluation:
        count = len(moves) if moves else None
        value = static_value(state, count)
        if not moves:
            return Evaluation(value, ())
        if not self.shaped_priors:
            share = 1.0 / len(moves)
            return Evaluation(value, tuple(share for _ in moves))
        return Evaluation(value, _shaped_priors(state, moves))


def static_value(state: GameState, move_count: int | None = None) -> float:
    """Side-to-move score in ``[-1, 1]``.

    ``move_count`` is the number of legal moves when the caller already has
    the list. ``None`` counts them.
    """
    if state.result is not None:
        outcome = state.outcome(state.color_to_move)
        return 0.0 if outcome is None else float(outcome)
    if move_count is None:
        move_count = len(state.legal_moves())
    me = state.color_to_move
    opponent = me.opposite
    surround = (_queen_ring(state, opponent) - _queen_ring(state, me)) / 6.0
    cover = _buried_queen_score(state, me)
    pins = _pin_score(state, me)
    mobility = math.tanh((move_count - 8) / 10.0)
    raw = 0.70 * surround + 0.30 * cover + 0.20 * pins + 0.15 * mobility
    if raw > 0.95:
        return 0.95
    if raw < -0.95:
        return -0.95
    return raw


def _queen_ring(state: GameState, color: Color) -> int:
    """How many of the six hexes around this queen are occupied."""
    pos = state.queen_position(color)
    if pos is None:
        return 0
    cells = state.board.cells
    return sum(1 for neighbor in pos.get_neighbors() if neighbor in cells)


def _buried_queen_score(state: GameState, me: Color) -> float:
    """``+1`` when the opponent's queen is under a stack, ``-1`` when ours is."""
    score = 0.0
    for color, weight in ((me.opposite, 1.0), (me, -1.0)):
        pos = state.queen_position(color)
        if pos is None:
            continue
        top = state.board.get_piece_at(pos)
        if top is not None and top.kind is not Bug.QUEEN:
            score += weight
    return score


def _pin_score(state: GameState, me: Color) -> float:
    """Positive when more of the opponent's ground pieces are pinned than ours."""
    cuts = articulation_hexes(state.board)
    mine = 0
    theirs = 0
    for hex_pos, stack in state.board.cells.items():
        if len(stack) != 1 or hex_pos not in cuts:
            continue
        if stack[-1].color is me:
            mine += 1
        else:
            theirs += 1
    return (theirs - mine) / 6.0


def _shaped_priors(state: GameState, moves: list[Move]) -> tuple[float, ...]:
    """Softmax of one-ply heuristic scores. Used only when priors are requested."""
    me = state.color_to_move
    scores: list[float] = []
    for move in moves:
        state.apply(move, record=False)
        try:
            if state.is_terminal():
                outcome = state.outcome(me)
                scores.append(0.0 if outcome is None else float(outcome) * 4.0)
            else:
                scores.append(-static_value(state))
        finally:
            state.undo()
    peak = max(scores)
    weights = [math.exp(min(8.0, score - peak)) for score in scores]
    total = sum(weights)
    if total <= 0.0:
        share = 1.0 / len(moves)
        return tuple(share for _ in moves)
    return tuple(weight / total for weight in weights)
