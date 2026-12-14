"""Opponents: random, one-ply greedy, and MCTS.

Every ``choose`` restores the position it was given. MCTS checks one ply of
terminal moves first, so a queen that can be surrounded on this turn is taken
even when the iteration budget is 1.
"""

from __future__ import annotations

import math
import random
from typing import Protocol

from game.fast import FastState
from game.moves import Move
from game.state import GameState

from mcts.eval import Evaluator, HeuristicEvaluator, static_value
from mcts.fastsearch import FastMCTS, FastNode, RolloutPolicy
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
    """Search bot with an immediate-win check in front.

    ``engine="fast"`` (the default) runs PUCT on the compact state: short
    rollouts (``rollout_policy``), heuristic priors, and reuse of the previous
    tree when the position is still in it. ``engine="reference"`` is the
    original UCT search on :class:`GameState`; its rollouts stay random.
    """

    def __init__(
        self,
        *,
        iterations: int | None = None,
        time_limit: float | None = None,
        exploration: float | None = None,
        seed: int | None = None,
        rollout_depth: int = 4,
        evaluator: Evaluator | None = None,
        algorithm: Algorithm = "puct",
        engine: str = "fast",
        epsilon: float = 0.15,
        rollout_policy: RolloutPolicy = "mixed",
    ) -> None:
        if engine not in {"fast", "reference"}:
            raise ValueError("engine must be 'fast' or 'reference'")
        self.engine = engine
        self.epsilon = epsilon
        self.rollout_policy: RolloutPolicy = rollout_policy
        self.searcher = MCTS(
            iterations=iterations,
            time_limit=time_limit,
            exploration=math.sqrt(2.0) if exploration is None else exploration,
            seed=seed,
            rollout_depth=rollout_depth,
            evaluator=evaluator,
            algorithm=algorithm,
        )
        self.fast_searcher = FastMCTS(
            iterations=iterations,
            time_limit=time_limit,
            exploration=1.4 if exploration is None else exploration,
            seed=seed,
            rollout_depth=rollout_depth,
            epsilon=epsilon,
            rollout_policy=rollout_policy,
        )
        self.last_result: SearchResult | None = None
        self._forest: dict[tuple[object, ...], FastNode] = {}

    def reset(self) -> None:
        """Drop a reused search tree after undo or a loaded game."""
        self._forest.clear()

    def choose(self, state: GameState) -> Move:
        winning = _immediate_win(state)
        if winning is not None:
            self._forest = {}
            self.last_result = SearchResult(winning, 0, 1.0, 0, ())
            return winning
        if self.engine == "reference":
            result = self.searcher.search(state)
            self.last_result = result
            return result.move
        fast = FastState.from_game(state)
        reuse = self._forest.get(fast.key())
        found = self.fast_searcher.search(fast, reuse=reuse)
        move = _avoid_instant_loss(state, fast.as_move(found.move))
        self.last_result = SearchResult(move, found.visits, found.value, found.iterations, ())
        self._remember(fast, found.root)
        return move

    def _remember(self, fast: FastState, root: FastNode) -> None:
        """Keep visited children and grandchildren so the next turn can resume."""
        index: dict[tuple[object, ...], FastNode] = {}
        for child in root.children:
            if child.visits == 0 or child.move is None:
                continue
            fast.apply(child.move)
            index[fast.key()] = child
            for grand in child.children:
                if grand.visits == 0 or grand.move is None:
                    continue
                fast.apply(grand.move)
                index[fast.key()] = grand
                fast.undo()
            fast.undo()
        self._forest = index


def _avoid_instant_loss(state: GameState, chosen: Move) -> Move:
    """If ``chosen`` loses on the spot and something else does not, play that."""
    me = state.color_to_move
    state.apply(chosen, record=False)
    try:
        losing = state.outcome(me) == -1.0
    finally:
        state.undo()
    if not losing:
        return chosen
    best: Move | None = None
    best_score = -10.0
    for move in state.legal_moves():
        state.apply(move, record=False)
        try:
            outcome = state.outcome(me)
            if outcome == -1.0:
                continue
            if state.is_terminal():
                score = 0.0 if outcome is None else float(outcome)
            else:
                score = -static_value(state)
        finally:
            state.undo()
        if best is None or score > best_score:
            best = move
            best_score = score
    return chosen if best is None else best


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
