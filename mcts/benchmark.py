"""Reference engine versus the compact engine, on one machine.

Run ``python -m mcts.benchmark``. The reference column is :class:`game.state.GameState`
as it stands in this tree (the stage-2 search state). The fast column is
:class:`game.fast.FastState`.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable

from game.fast import FastState
from game.perft import perft
from game.state import GameState

from mcts.bench import describe_hardware
from mcts.fastsearch import FastMCTS
from mcts.search import MCTS


def main() -> None:
    print(describe_hardware())
    print(f"{'measure':<28} {'reference':>14} {'fast':>14} {'speedup':>10}")
    position = _midgame(16)
    fast = FastState.from_game(position)
    ref_gen = _rate(lambda: position.legal_moves(), 0.4)
    fast_gen = _rate(lambda: fast.legal_moves(), 0.4)
    _row("legal moves / s", ref_gen, fast_gen)

    ref_perft = _perft_rate_reference(4)
    fast_perft = _perft_rate_fast(4)
    _row("perft 4 nodes / s", ref_perft, fast_perft)

    ref_roll = _rollout_rate(position, fast=False, seconds=0.8, depth=24)
    fast_roll = _rollout_rate(position, fast=True, seconds=0.8, depth=24)
    _row("rollouts / s (depth 24)", ref_roll, fast_roll)

    ref_iter = _iteration_rate(position, fast=False, seconds=0.8)
    fast_iter = _iteration_rate(position, fast=True, seconds=0.8)
    _row("MCTS iterations / s", ref_iter, fast_iter)


def _midgame(plies: int) -> GameState:
    rng = random.Random(0)
    state = GameState()
    for _ in range(plies):
        if state.is_terminal():
            break
        state.apply(rng.choice(state.legal_moves()), record=False)
    return state


def _rate(call: Callable[[], object], seconds: float) -> float:
    started = time.perf_counter()
    count = 0
    while time.perf_counter() - started < seconds:
        call()
        count += 1
    elapsed = time.perf_counter() - started
    return count / elapsed if elapsed else 0.0


def _perft_rate_reference(depth: int) -> float:
    started = time.perf_counter()
    nodes = perft(GameState(allow_queen_first=False), depth)
    elapsed = time.perf_counter() - started
    return nodes / elapsed if elapsed else 0.0


def _perft_rate_fast(depth: int) -> float:
    started = time.perf_counter()
    nodes = FastState(allow_queen_first=False).perft(depth)
    elapsed = time.perf_counter() - started
    return nodes / elapsed if elapsed else 0.0


def _rollout_rate(position: GameState, *, fast: bool, seconds: float, depth: int) -> float:
    if fast:
        return _roll_fast(FastState.from_game(position), seconds, depth)
    return _roll_reference(position.copy(), seconds, depth)


def _roll_reference(state: GameState, seconds: float, depth: int) -> float:
    rng = random.Random(1)
    started = time.perf_counter()
    count = 0
    while time.perf_counter() - started < seconds:
        applied = 0
        for _ in range(depth):
            if state.is_terminal():
                break
            state.apply(rng.choice(state.legal_moves()), record=False)
            applied += 1
        for _ in range(applied):
            state.undo()
        count += 1
    elapsed = time.perf_counter() - started
    return count / elapsed if elapsed else 0.0


def _roll_fast(state: FastState, seconds: float, depth: int) -> float:
    rng = random.Random(1)
    started = time.perf_counter()
    count = 0
    while time.perf_counter() - started < seconds:
        applied = 0
        for _ in range(depth):
            if state.is_terminal():
                break
            state.apply(rng.choice(state.legal_moves()))
            applied += 1
        for _ in range(applied):
            state.undo()
        count += 1
    elapsed = time.perf_counter() - started
    return count / elapsed if elapsed else 0.0


def _iteration_rate(position: GameState, *, fast: bool, seconds: float) -> float:
    if fast:
        search = FastMCTS(time_limit=seconds, rollout_depth=4, seed=0)
        result = search.search(FastState.from_game(position))
        return result.iterations / seconds
    search_ref = MCTS(time_limit=seconds, rollout_depth=8, seed=0)
    result_ref = search_ref.search(position.copy())
    return result_ref.iterations / seconds


def _row(label: str, reference: float, fast: float) -> None:
    speedup = fast / reference if reference else 0.0
    print(f"{label:<28} {reference:14.1f} {fast:14.1f} {speedup:9.2f}x")


if __name__ == "__main__":
    main()
