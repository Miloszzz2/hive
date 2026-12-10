"""Piece identities for the base Hive set.

Expansions (Mosquito, Ladybug, Pillbug) are named so later stages can add them
without renaming the base pieces, but they cannot be constructed yet.
"""

from __future__ import annotations

from enum import Enum


class Color(Enum):
    """A player. White moves first."""

    WHITE = "w"
    BLACK = "b"

    @property
    def opposite(self) -> Color:
        if self is Color.WHITE:
            return Color.BLACK
        return Color.WHITE

    @property
    def label(self) -> str:
        if self is Color.WHITE:
            return "White"
        return "Black"


class Bug(Enum):
    """Insect type. Values are the UHP letters."""

    QUEEN = "Q"
    BEETLE = "B"
    GRASSHOPPER = "G"
    SPIDER = "S"
    ANT = "A"
    MOSQUITO = "M"
    LADYBUG = "L"
    PILLBUG = "P"


# Printed rulebook counts for one player.
SUPPLY: dict[Bug, int] = {
    Bug.QUEEN: 1,
    Bug.BEETLE: 2,
    Bug.GRASSHOPPER: 3,
    Bug.SPIDER: 2,
    Bug.ANT: 3,
}

BASE_BUGS: tuple[Bug, ...] = (
    Bug.QUEEN,
    Bug.BEETLE,
    Bug.GRASSHOPPER,
    Bug.SPIDER,
    Bug.ANT,
)

# Order used when listing placement moves. Matches the UHP ``validmoves``
# example ``wS1;wB1;wG1;wA1`` (queen appended when the rules allow it).
PLACEMENT_ORDER: tuple[Bug, ...] = (
    Bug.SPIDER,
    Bug.BEETLE,
    Bug.GRASSHOPPER,
    Bug.ANT,
    Bug.QUEEN,
)

EXPANSION_BUGS: frozenset[Bug] = frozenset({Bug.MOSQUITO, Bug.LADYBUG, Bug.PILLBUG})


class Piece:
    """One physical tile.

    ``number`` is the 1-based UHP index. The queen's index is always 1 and is
    omitted when the piece is printed (``wQ``, not ``wQ1``). Identical tiles are
    placed in index order, so a legal placement always uses the lowest index
    still in hand. That matches UHP: ``wA2`` is not a distinct placement while
    ``wA1`` is still in hand.
    """

    __slots__ = ("color", "kind", "number")

    def __init__(self, color: Color, kind: Bug, number: int = 1) -> None:
        if kind in EXPANSION_BUGS:
            raise ValueError(f"{kind.name.lower()} is not implemented (expansion piece)")
        maximum = SUPPLY[kind]
        if kind is Bug.QUEEN and number != 1:
            raise ValueError("the queen has no index")
        if not 1 <= number <= maximum:
            raise ValueError(f"{kind.value} index {number} is outside 1..{maximum}")
        self.color = color
        self.kind = kind
        self.number = number

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Piece):
            return False
        return self.color is other.color and self.kind is other.kind and self.number == other.number

    def __hash__(self) -> int:
        return hash((self.color, self.kind, self.number))

    def __repr__(self) -> str:
        return f"Piece({self.color.name}, {self.kind.name}, {self.number})"

    def __str__(self) -> str:
        if self.kind is Bug.QUEEN:
            return f"{self.color.value}Q"
        return f"{self.color.value}{self.kind.value}{self.number}"
