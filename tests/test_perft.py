"""Move-generation counts checked against Mzinga's published perft table.

Source: https://github.com/jonthysell/Mzinga/wiki/Perft (MzingaPerft 0.12.9).

The table is for the base game with Mzinga's move generator:

* the queen cannot be played on a player's first turn
* identical tiles in hand contribute one placement, not one per index
* pass is the only move when nothing else is legal, and it counts as one node
* a finished game generates no moves

Depth 5 is the first depth that includes piece movement (White's third turn,
after a queen placed on turn 2). Depths 1-4 are placements only and already
pin down the opening rules.
"""

from __future__ import annotations

import pytest
from game.perft import perft, perft_divide
from game.state import GameState

# Published base-game node counts. Higher depths exist; these are the ones
# this suite actually recomputes.
MZINGA_BASE = {
    0: 1,
    1: 4,
    2: 96,
    3: 1440,
    4: 21600,
    5: 516240,
}


@pytest.mark.parametrize("depth", sorted(MZINGA_BASE))
def test_mzinga_base_perft(depth: int) -> None:
    state = GameState(allow_queen_first=False)
    assert perft(state, depth) == MZINGA_BASE[depth]


def test_perft_divide_matches_the_second_ply() -> None:
    state = GameState(allow_queen_first=False)
    counts = perft_divide(state, 2)
    # Four opening tiles, and Black answers with 4 tiles on 6 edges.
    assert counts == {"wS1": 24, "wB1": 24, "wG1": 24, "wA1": 24}
    assert sum(counts.values()) == MZINGA_BASE[2]


def test_perft_restores_the_position() -> None:
    state = GameState(allow_queen_first=False)
    start = state.position_key()
    perft(state, 3)
    assert state.position_key() == start
