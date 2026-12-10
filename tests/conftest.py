"""Shared constructors for rules-engine tests."""

from __future__ import annotations

from game.hex import Hex
from game.notation import parse_piece
from game.pieces import Color, Piece
from game.state import GameState


def hive(
    *placements: tuple[str, int, int],
    to_move: Color = Color.WHITE,
    turn: int = 5,
    allow_queen_first: bool = True,
) -> GameState:
    """Position from ``(uhp piece, q, r)`` triples.

    Repeating a coordinate stacks, bottom piece first. ``turn`` is the current
    player's 1-based turn number. The default is past the queen deadline so
    movement tests are not distracted by placement.
    """
    stacks: dict[Hex, list[Piece]] = {}
    for code, q, r in placements:
        stacks.setdefault(Hex(q, r), []).append(parse_piece(code))
    return GameState.from_stacks(
        stacks,
        to_move=to_move,
        turn=turn,
        allow_queen_first=allow_queen_first,
    )


def moving(state: GameState, code: str) -> set[Hex]:
    """Destination hexes of relocations of ``code`` (placements excluded)."""
    piece = parse_piece(code)
    return {
        move.dest
        for move in state.legal_moves()
        if move.piece == piece and move.dest is not None and not move.is_placement
    }
