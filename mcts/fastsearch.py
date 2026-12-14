"""PUCT on :class:`game.fast.FastState`.

Leaf values come from a short rollout scored by the same queen, stack, pin,
and mobility features as the reference heuristic. The rollout policy is
``mixed`` (epsilon-greedy, the default), ``random``, or ``heuristic``. The
heuristic is the same cheap tactical score the priors use: steps toward the
enemy queen, steps off your own. Priors are a softmax of that score, so the
tree tries forcing moves before quiet ones. The reference engine is not used
inside the loop.
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from typing import Literal

from game.fast import (
    DELTAS,
    KIND_BEETLE,
    FastMove,
    FastState,
    decode,
)

RolloutPolicy = Literal["mixed", "random", "heuristic"]

_DELTA_SET = set(DELTAS)


@dataclass(slots=True)
class FastNode:
    move: FastMove | None
    prior: float
    parent: FastNode | None = None
    children: list[FastNode] = field(default_factory=list)
    visits: int = 0
    value_sum: float = 0.0
    expanded: bool = False

    @property
    def q(self) -> float:
        if self.visits == 0:
            return 0.0
        return self.value_sum / self.visits


@dataclass(frozen=True, slots=True)
class FastSearchResult:
    move: FastMove
    visits: int
    value: float
    iterations: int
    root: FastNode


class FastMCTS:
    """Time- or iteration-limited PUCT. ``seed`` replays the same tie breaks."""

    def __init__(
        self,
        *,
        iterations: int | None = None,
        time_limit: float | None = None,
        exploration: float = 1.4,
        seed: int | None = None,
        rollout_depth: int = 4,
        epsilon: float = 0.15,
        rollout_policy: RolloutPolicy = "mixed",
    ) -> None:
        if iterations is not None and iterations < 1:
            raise ValueError("iterations must be at least 1")
        if time_limit is not None and time_limit < 0:
            raise ValueError("time_limit must be non-negative")
        if rollout_depth < 0:
            raise ValueError("rollout_depth must be non-negative")
        if rollout_policy not in ("mixed", "random", "heuristic"):
            raise ValueError("rollout_policy must be 'mixed', 'random', or 'heuristic'")
        if not 0.0 <= epsilon <= 1.0:
            raise ValueError("epsilon must be between 0 and 1")
        self.iterations = iterations
        self.time_limit = time_limit
        self.exploration = exploration
        self.seed = seed
        self.rollout_depth = rollout_depth
        self.epsilon = epsilon
        self.rollout_policy: RolloutPolicy = rollout_policy
        self._rng = random.Random(seed)

    def search(self, state: FastState, *, reuse: FastNode | None = None) -> FastSearchResult:
        if state.is_terminal():
            raise ValueError("the game is already over")
        self._rng.seed(self.seed)
        root = reuse if reuse is not None else FastNode(None, 1.0, None)
        root.parent = None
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
        move = chosen.move
        if move is None:
            raise RuntimeError("root child is missing its move")
        return FastSearchResult(move, root.visits, root.q, iterations, root)

    def _simulate(self, state: FastState, root: FastNode) -> None:
        node = root
        applied = 0
        try:
            while node.expanded and node.children and not state.is_terminal():
                node = _select(node, self.exploration)
                move = node.move
                if move is None:
                    raise RuntimeError("selected node has no move")
                state.apply(move)
                applied += 1
            if state.is_terminal():
                value = _terminal(state)
            else:
                moves = state.legal_moves()
                if not node.expanded:
                    priors = _priors(state, moves)
                    node.children = [
                        FastNode(move, prior, node)
                        for move, prior in zip(moves, priors, strict=True)
                    ]
                    node.expanded = True
                if node.children:
                    node = _select(node, self.exploration)
                    move = node.move
                    if move is None:
                        raise RuntimeError("expanded node has no move")
                    state.apply(move)
                    applied += 1
                    value = _terminal(state) if state.is_terminal() else self._rollout(state)
                else:
                    value = fast_value(state, 0)
            _backup(node, value)
        finally:
            for _ in range(applied):
                state.undo()

    def _rollout(self, state: FastState) -> float:
        perspective = state.side
        applied = 0
        passes = 0
        seen: dict[tuple[object, ...], int] = {}
        value: float | None = None
        try:
            for _ in range(self.rollout_depth):
                if state.is_terminal():
                    outcome = state.outcome(perspective)
                    value = 0.0 if outcome is None else outcome
                    break
                key = state.key()
                seen[key] = seen.get(key, 0) + 1
                if seen[key] >= 3:
                    value = 0.0
                    break
                moves = state.legal_moves()
                move = choose_rollout_move(
                    state, moves, self._rng, self.rollout_policy, self.epsilon
                )
                if move[0] == 0:
                    passes += 1
                else:
                    passes = 0
                state.apply(move)
                applied += 1
                if passes >= 2:
                    value = 0.0
                    break
            if value is None:
                heuristic = fast_value(state, None)
                value = heuristic if state.side == perspective else -heuristic
            return value
        finally:
            for _ in range(applied):
                state.undo()


def fast_value(state: FastState, move_count: int | None) -> float:
    """Side-to-move score in ``[-1, 1]``. Non-terminal scores stay inside 0.95."""
    if state.result != 0:
        outcome = state.outcome(state.side)
        return 0.0 if outcome is None else float(outcome)
    if move_count is None:
        move_count = len(state.legal_moves())
    me = state.side
    opponent = 1 - me
    surround = (_ring(state, opponent) - _ring(state, me)) / 6.0
    cover = _buried(state, me)
    pins = _pins(state, me)
    mobility = math.tanh((move_count - 8) / 10.0)
    raw = 0.72 * surround + 0.34 * cover + 0.22 * pins + 0.16 * mobility
    if raw > 0.95:
        return 0.95
    if raw < -0.95:
        return -0.95
    return raw


def _ring(state: FastState, color: int) -> int:
    queen = state.queen[color]
    if queen < 0:
        return 0
    stacks = state.stacks
    return sum(1 for delta in DELTAS if queen + delta in stacks)


def _buried(state: FastState, me: int) -> float:
    score = 0.0
    for color, weight in ((1 - me, 1.0), (me, -1.0)):
        queen = state.queen[color]
        if queen < 0:
            continue
        stack = state.stacks.get(queen)
        if stack and decode(stack[-1])[1] != 0:
            score += weight
    return score


def _pins(state: FastState, me: int) -> float:
    cuts = state._cuts()
    mine = 0
    theirs = 0
    for key, stack in state.stacks.items():
        if len(stack) != 1 or key not in cuts:
            continue
        if decode(stack[-1])[0] == me:
            mine += 1
        else:
            theirs += 1
    return (theirs - mine) / 6.0


def _logit(state: FastState, move: FastMove) -> float:
    piece_id, origin, dest = move
    if piece_id == 0:
        return -4.0
    me = state.side
    opponent = 1 - me
    score = 0.0
    enemy_queen = state.queen[opponent]
    my_queen = state.queen[me]
    if enemy_queen >= 0:
        if dest == enemy_queen:
            score += 4.5
        elif dest - enemy_queen in _DELTA_SET:
            score += 2.6
        if origin >= 0 and origin != enemy_queen and origin - enemy_queen in _DELTA_SET:
            score -= 2.2
    if my_queen >= 0:
        if dest != my_queen and dest - my_queen in _DELTA_SET:
            score -= 2.4
        if origin >= 0 and origin != my_queen and origin - my_queen in _DELTA_SET:
            score += 1.4
    if decode(piece_id)[1] == KIND_BEETLE:
        score += 0.35
    return score


def _priors(state: FastState, moves: list[FastMove]) -> tuple[float, ...]:
    if not moves:
        return ()
    scores = [_logit(state, move) for move in moves]
    peak = max(scores)
    weights = [math.exp(min(6.0, score - peak)) for score in scores]
    total = sum(weights)
    return tuple(weight / total for weight in weights)


def choose_rollout_move(
    state: FastState,
    moves: list[FastMove],
    rng: random.Random,
    policy: RolloutPolicy,
    epsilon: float,
) -> FastMove:
    """One rollout step.

    ``heuristic`` always plays the cheap queen-distance score. ``random`` is
    uniform. ``mixed`` plays uniform with probability ``epsilon`` and the
    heuristic otherwise, which is what the bot has always done at 0.15.
    """
    if not moves:
        raise ValueError("no moves")
    if policy == "heuristic":
        return _best_logit(state, moves)
    if policy == "random":
        return rng.choice(moves)
    if rng.random() < epsilon:
        return rng.choice(moves)
    return _best_logit(state, moves)


def _best_logit(state: FastState, moves: list[FastMove]) -> FastMove:
    best = moves[0]
    best_score = -1e9
    for move in moves:
        score = _logit(state, move)
        if score > best_score:
            best_score = score
            best = move
    return best


def _select(node: FastNode, exploration: float) -> FastNode:
    scale = math.sqrt(max(1, node.visits))
    best: FastNode | None = None
    best_score = -math.inf
    for child in node.children:
        q_for_parent = 0.0 if child.visits == 0 else -child.q
        score = q_for_parent + exploration * child.prior * scale / (1 + child.visits)
        if score > best_score:
            best_score = score
            best = child
    if best is None:
        raise RuntimeError("selection on a node with no children")
    return best


def _backup(node: FastNode, value: float) -> None:
    current: FastNode | None = node
    while current is not None:
        current.visits += 1
        current.value_sum += value
        value = -value
        current = current.parent


def _terminal(state: FastState) -> float:
    outcome = state.outcome(state.side)
    return 0.0 if outcome is None else float(outcome)
