"""Perft: count positions reachable in ``depth`` plies.

The numbers for the base game, with the queen forbidden on each player's first
turn and one placement per insect type, are published by Mzinga:

https://github.com/jonthysell/Mzinga/wiki/Perft
"""

from __future__ import annotations

import time

from game.notation import format_move
from game.state import GameState


def perft(state: GameState, depth: int) -> int:
    """Number of positions ``depth`` plies from ``state``.

    ``perft(state, 0)`` is 1. A finished game has no moves, so it contributes
    no deeper positions. The state is restored before this returns.
    """
    if depth == 0:
        return 1
    total = 0
    for move in state.legal_moves():
        state.apply(move, record=False)
        try:
            total += perft(state, depth - 1)
        finally:
            state.undo()
    return total


def perft_divide(state: GameState, depth: int) -> dict[str, int]:
    """Map each legal move's UHP string to ``perft(depth - 1)`` after that move.

    ``depth`` must be at least 1. The values sum to :func:`perft`.
    """
    if depth < 1:
        raise ValueError("divide depth starts at 1")
    counts: dict[str, int] = {}
    for move in state.legal_moves():
        label = format_move(move, state.board)
        state.apply(move, record=False)
        try:
            counts[label] = perft(state, depth - 1)
        finally:
            state.undo()
    return counts


def _benchmark(max_depth: int) -> None:
    for depth in range(max_depth + 1):
        state = GameState(allow_queen_first=False)
        started = time.perf_counter()
        nodes = perft(state, depth)
        elapsed = time.perf_counter() - started
        rate = nodes / elapsed / 1000 if elapsed else 0.0
        print(f"depth {depth}: {nodes} in {elapsed:.3f}s ({rate:.1f} KN/s)")


if __name__ == "__main__":
    _benchmark(6)
