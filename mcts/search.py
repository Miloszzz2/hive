"""UCT Monte Carlo tree search, with a PUCT selection path for later priors.

The tree is built by mutating one :class:`~game.state.GameState` with
``apply(..., record=False)`` and ``undo``. Each simulation:

1. Walks from the root by UCT (or PUCT) through expanded nodes.
2. Expands the leaf, listing every legal move and storing the evaluator's prior.
3. Plays one untried child and finishes with a random rollout.
4. Backs the value up, negating at each ply so every node stores the value for
   the player about to move there.

A rollout stops at a rules finish, a repeated position, two passes in a row,
or ``rollout_depth``. The cutoff returns the evaluator's heuristic. That is the
same :class:`~mcts.eval.Evaluator` a network will implement: value plus priors.
UCT does not read the priors. PUCT does (``algorithm="puct"``).
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from typing import Literal

from game.moves import Move
from game.pieces import Color
from game.state import GameState

from mcts.eval import Evaluator, HeuristicEvaluator
from mcts.keys import repetition_key

Algorithm = Literal["uct", "puct"]


@dataclass(slots=True)
class Node:
    """One position in the search tree. ``move`` is how the parent got here."""

    move: Move | None
    prior: float
    parent: Node | None = None
    children: list[Node] = field(default_factory=list)
    visits: int = 0
    value_sum: float = 0.0
    expanded: bool = False

    @property
    def q(self) -> float:
        """Mean value for the player to move at this node."""
        if self.visits == 0:
            return 0.0
        return self.value_sum / self.visits


@dataclass(frozen=True, slots=True)
class SearchResult:
    """The move the search would play, plus the root statistics."""

    move: Move
    visits: int
    value: float
    iterations: int
    child_visits: tuple[tuple[str, int, float], ...]


class MCTS:
    """Configurable UCT search.

    Stop when ``iterations`` simulations have finished or ``time_limit`` seconds
    have passed, whichever comes first. At least one simulation always runs.
    ``seed`` fixes the rollout RNG so the same position and budget replay.
    """

    def __init__(
        self,
        *,
        iterations: int | None = None,
        time_limit: float | None = None,
        exploration: float = math.sqrt(2.0),
        seed: int | None = None,
        rollout_depth: int = 24,
        evaluator: Evaluator | None = None,
        algorithm: Algorithm = "uct",
    ) -> None:
        if iterations is not None and iterations < 1:
            raise ValueError("iterations must be at least 1")
        if time_limit is not None and time_limit < 0:
            raise ValueError("time_limit must be non-negative")
        if rollout_depth < 0:
            raise ValueError("rollout_depth must be non-negative")
        if algorithm not in ("uct", "puct"):
            raise ValueError("algorithm must be 'uct' or 'puct'")
        self.iterations = iterations
        self.time_limit = time_limit
        self.exploration = exploration
        self.seed = seed
        self.rollout_depth = rollout_depth
        self.evaluator: Evaluator = evaluator if evaluator is not None else HeuristicEvaluator()
        self.algorithm: Algorithm = algorithm
        self._rng = random.Random(seed)

    def search(self, state: GameState) -> SearchResult:
        """Pick a move. ``state`` is restored before this returns."""
        if state.is_terminal():
            raise ValueError("the game is already over")
        self._rng.seed(self.seed)
        root = Node(move=None, prior=1.0, parent=None)
        iterations = 0
        started = time.perf_counter()
        deadline = None if self.time_limit is None else started + self.time_limit
        cap = self.iterations if self.iterations is not None else None
        if cap is None and deadline is None:
            cap = 200
        while True:
            if cap is not None and iterations >= cap:
                break
            if deadline is not None and iterations >= 1 and time.perf_counter() >= deadline:
                break
            self._simulate(state, root)
            iterations += 1
            if iterations > 1_000_000:
                break
        if not root.children:
            raise ValueError("search produced no moves")
        chosen = max(root.children, key=lambda child: (child.visits, -child.q))
        chosen_move = chosen.move
        if chosen_move is None:
            raise RuntimeError("root child is missing its move")
        details = tuple(
            (_label(child.move), child.visits, -child.q)
            for child in root.children
            if child.move is not None
        )
        root_value = root.q
        return SearchResult(
            move=chosen_move,
            visits=root.visits,
            value=root_value,
            iterations=iterations,
            child_visits=details,
        )

    def _simulate(self, state: GameState, root: Node) -> None:
        node = root
        applied = 0
        try:
            while node.expanded and node.children and not state.is_terminal():
                node = self._select(node)
                move = node.move
                if move is None:
                    raise RuntimeError("selected node has no move")
                state.apply(move, record=False)
                applied += 1
            if state.is_terminal():
                value = _terminal_value(state)
            else:
                moves = state.legal_moves()
                evaluation = self.evaluator.evaluate(state, moves)
                if not node.expanded:
                    priors = _align_priors(moves, evaluation.priors)
                    node.children = [
                        Node(move=move, prior=prior, parent=node)
                        for move, prior in zip(moves, priors, strict=True)
                    ]
                    node.expanded = True
                if node.children and not state.is_terminal():
                    node = self._select(node)
                    move = node.move
                    if move is None:
                        raise RuntimeError("expanded node has no move")
                    state.apply(move, record=False)
                    applied += 1
                    value = _terminal_value(state) if state.is_terminal() else self._rollout(state)
                else:
                    value = evaluation.value
            _backup(node, value)
        finally:
            for _ in range(applied):
                state.undo()

    def _select(self, node: Node) -> Node:
        if self.algorithm == "puct":
            return self._select_puct(node)
        return self._select_uct(node)

    def _select_uct(self, node: Node) -> Node:
        log_parent = math.log(max(1, node.visits))
        best: Node | None = None
        best_score = -math.inf
        for child in node.children:
            if child.visits == 0:
                score = math.inf
            else:
                # ``child.q`` is for the player facing the child. The parent
                # wants the opposite.
                score = -child.q + self.exploration * math.sqrt(log_parent / child.visits)
            if score > best_score:
                best_score = score
                best = child
        if best is None:
            raise RuntimeError("UCT selection on a node with no children")
        return best

    def _select_puct(self, node: Node) -> Node:
        sqrt_parent = math.sqrt(max(1, node.visits))
        best: Node | None = None
        best_score = -math.inf
        for child in node.children:
            q_for_parent = 0.0 if child.visits == 0 else -child.q
            score = q_for_parent + self.exploration * child.prior * sqrt_parent / (1 + child.visits)
            if score > best_score:
                best_score = score
                best = child
        if best is None:
            raise RuntimeError("PUCT selection on a node with no children")
        return best

    def _rollout(self, state: GameState) -> float:
        """Random playout. Returns a value for the player about to move now."""
        perspective = state.color_to_move
        applied = 0
        passes = 0
        seen: dict[tuple[object, ...], int] = {}
        value: float | None = None
        try:
            for _ in range(self.rollout_depth):
                if state.is_terminal():
                    value = _value_for(state, perspective)
                    break
                key = repetition_key(state)
                seen[key] = seen.get(key, 0) + 1
                if seen[key] >= 3:
                    value = 0.0
                    break
                moves = state.legal_moves()
                move = self._rng.choice(moves)
                if move.is_pass:
                    passes += 1
                else:
                    passes = 0
                state.apply(move, record=False)
                applied += 1
                if passes >= 2:
                    value = 0.0
                    break
            if value is None:
                heuristic = self.evaluator.evaluate(state, []).value
                value = heuristic if state.color_to_move is perspective else -heuristic
            return value
        finally:
            for _ in range(applied):
                state.undo()


def _backup(node: Node, value_for_player_here: float) -> None:
    current: Node | None = node
    value = value_for_player_here
    while current is not None:
        current.visits += 1
        current.value_sum += value
        value = -value
        current = current.parent


def _terminal_value(state: GameState) -> float:
    outcome = state.outcome(state.color_to_move)
    return 0.0 if outcome is None else float(outcome)


def _value_for(state: GameState, color: Color) -> float:
    outcome = state.outcome(color)
    return 0.0 if outcome is None else float(outcome)


def _align_priors(moves: list[Move], priors: tuple[float, ...]) -> tuple[float, ...]:
    if len(priors) == len(moves) and moves:
        total = sum(priors)
        if total > 0:
            return tuple(prior / total for prior in priors)
    if not moves:
        return ()
    share = 1.0 / len(moves)
    return tuple(share for _ in moves)


def _label(move: Move | None) -> str:
    if move is None or move.is_pass or move.piece is None:
        return "pass"
    dest = "?" if move.dest is None else f"{move.dest.q},{move.dest.r}"
    origin = "hand" if move.origin is None else f"{move.origin.q},{move.origin.r}"
    return f"{move.piece}:{origin}->{dest}"
