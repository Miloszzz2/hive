"""Opponents: random, one-ply greedy, and MCTS.

Every ``choose`` restores the position it was given. MCTS checks one ply of
terminal moves first, so a queen that can be surrounded on this turn is taken
even when the iteration budget is 1.
"""

from __future__ import annotations

import math
import random
from typing import Protocol

from game.moves import Move
from game.state import GameState

from mcts.eval import Evaluator, HeuristicEvaluator
from mcts.search import MCTS, Algorithm, SearchResult


class Bot(Protocol):
    """Something that can pick a legal move."""

    def choose(self, state: GameState) -> Move:
        """Return a move for the player about to move. Do not keep ``state`` changed."""
        ...


class RandomBot:
    """Uniform over the legal moves. ``seed`` makes a match replayable."""

    def __init__(self, seed: int | None = None) -> None:
        self.rng = random.Random(seed)

    def choose(self, state: GameState) -> Move:
        return self.rng.choice(state.legal_moves())


class GreedyBot:
    """One ply of :class:`HeuristicEvaluator`.

    A move that ends the game uses the real outcome. Anything else is scored by
    the negation of the opponent's heuristic, so surrounding their queen outranks
    a quiet move, and walling in your own queen is the worst score.
    """

    def __init__(self, evaluator: Evaluator | None = None) -> None:
        self.evaluator: Evaluator = evaluator if evaluator is not None else HeuristicEvaluator()

    def choose(self, state: GameState) -> Move:
        me = state.color_to_move
        moves = state.legal_moves()
        if not moves:
            raise ValueError("the game is already over")
        best = moves[0]
        best_score = -10.0
        for move in moves:
            state.apply(move, record=False)
            try:
                if state.is_terminal():
                    outcome = state.outcome(me)
                    score = 0.0 if outcome is None else float(outcome)
                else:
                    score = -self.evaluator.evaluate(state, state.legal_moves()).value
            finally:
                state.undo()
            if score > best_score:
                best_score = score
                best = move
        return best


class MCTSBot:
    """UCT (or PUCT) over :class:`MCTS`, with an immediate-win check in front."""

    def __init__(
        self,
        *,
        iterations: int | None = None,
        time_limit: float | None = None,
        exploration: float | None = None,
        seed: int | None = None,
        rollout_depth: int = 24,
        evaluator: Evaluator | None = None,
        algorithm: Algorithm = "uct",
    ) -> None:
        self.searcher = MCTS(
            iterations=iterations,
            time_limit=time_limit,
            exploration=math.sqrt(2.0) if exploration is None else exploration,
            seed=seed,
            rollout_depth=rollout_depth,
            evaluator=evaluator,
            algorithm=algorithm,
        )
        self.last_result: SearchResult | None = None

    def choose(self, state: GameState) -> Move:
        winning = _immediate_win(state)
        if winning is not None:
            self.last_result = SearchResult(
                move=winning,
                visits=0,
                value=1.0,
                iterations=0,
                child_visits=(),
            )
            return winning
        result = self.searcher.search(state)
        self.last_result = result
        return result.move


def _immediate_win(state: GameState) -> Move | None:
    me = state.color_to_move
    for move in state.legal_moves():
        state.apply(move, record=False)
        try:
            outcome = state.outcome(me)
            won = outcome == 1.0
        finally:
            state.undo()
        if won:
            return move
    return None
