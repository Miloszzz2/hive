"""Moves on a Hive board.

A move is either a pass, a placement from hand (``origin is None``), or a
relocation of a piece that is already on the board. Beetles relocating onto an
occupied hex are ordinary relocations whose destination happens to be occupied.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from game.hex import Hex
    from game.pieces import Piece


class Move:
    """A single ply.

    ``piece`` is ``None`` only for a pass. Placements have a destination and no
    origin. The object is immutable and hashable so it can be used in sets.
    """

    __slots__ = ("dest", "origin", "piece")

    def __init__(
        self,
        piece: Piece | None,
        origin: Hex | None,
        dest: Hex | None,
    ) -> None:
        if piece is None and (origin is not None or dest is not None):
            raise ValueError("a pass move has no piece and no hexes")
        if piece is not None and dest is None:
            raise ValueError("a piece move needs a destination")
        self.piece = piece
        self.origin = origin
        self.dest = dest

    @property
    def is_pass(self) -> bool:
        return self.piece is None

    @property
    def is_placement(self) -> bool:
        return self.piece is not None and self.origin is None

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Move):
            return False
        return self.piece == other.piece and self.origin == other.origin and self.dest == other.dest

    def __hash__(self) -> int:
        return hash((self.piece, self.origin, self.dest))

    def __repr__(self) -> str:
        if self.is_pass:
            return "Move(pass)"
        return f"Move({self.piece}, {self.origin}, {self.dest})"


PASS: Move = Move(None, None, None)
