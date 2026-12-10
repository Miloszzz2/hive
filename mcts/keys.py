"""Position identity for repetition inside search and matches.

:meth:`game.state.GameState.position_key` includes the ply, because the
queen-placement deadline depends on it. Once both queens are on the board the
deadline is over, and the same hive at a later ply is the same position for
repetition. The key below is that position key with the ply cleared in that case.
"""

from __future__ import annotations

from game.pieces import Color
from game.state import GameState


def repetition_key(state: GameState) -> tuple[object, ...]:
    """Translation-invariant key. Ply is kept only while a queen is still in hand."""
    key = state.position_key()
    both_queens = (
        state.queen_position(Color.WHITE) is not None
        and state.queen_position(Color.BLACK) is not None
    )
    ply = 0 if both_queens else key[1]
    return (key[0], ply, key[2], key[4], key[5])
