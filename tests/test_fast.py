"""The compact engine matches the reference engine and Mzinga's perft table."""

from __future__ import annotations

import random

import pytest
from game.fast import FastState, fast_identity, move_identity
from game.perft import perft
from game.state import GameState

# Published Mzinga base counts. See tests/test_perft.py.
MZINGA_BASE = {0: 1, 1: 4, 2: 96, 3: 1440, 4: 21600, 5: 516240}


@pytest.mark.parametrize("depth", sorted(MZINGA_BASE))
def test_fast_perft_matches_mzinga(depth: int) -> None:
    assert FastState(allow_queen_first=False).perft(depth) == MZINGA_BASE[depth]


def test_fast_perft_matches_the_reference_engine() -> None:
    for allow_queen_first in (True, False):
        fast = FastState(allow_queen_first=allow_queen_first)
        reference = GameState(allow_queen_first=allow_queen_first)
        for depth in range(5):
            assert fast.perft(depth) == perft(reference, depth)


def test_random_games_have_the_same_legal_moves_and_undo() -> None:
    rng = random.Random(0)
    for allow_queen_first in (True, False):
        for _game in range(6):
            reference = GameState(allow_queen_first=allow_queen_first)
            fast = FastState.from_game(reference)
            for _ply in range(25):
                reference_moves = {move_identity(move) for move in reference.legal_moves()}
                fast_moves = {fast_identity(move) for move in fast.legal_moves()}
                assert reference_moves == fast_moves
                if reference.is_terminal():
                    assert fast.is_terminal()
                    break
                chosen = rng.choice(reference.legal_moves())
                identity = move_identity(chosen)
                fast_choice = next(
                    move for move in fast.legal_moves() if fast_identity(move) == identity
                )
                reference.apply(chosen, record=False)
                fast.apply(fast_choice)
                reference.undo()
                fast.undo()
                assert {move_identity(move) for move in reference.legal_moves()} == {
                    fast_identity(move) for move in fast.legal_moves()
                }
                reference.apply(chosen, record=False)
                fast.apply(fast_choice)
                assert (reference.result is None) == (fast.result == 0)
