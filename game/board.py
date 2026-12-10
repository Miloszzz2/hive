"""Hive board: a sparse map of hexes to stacks.

The bottom of a stack is index 0 and the top (the only piece that can move,
and the piece whose colour counts for placement) is index -1. Empty stacks are
not stored.
"""

from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING

from game.hex import Hex
from game.pieces import Bug, Color, Piece

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator


class Board:
    """Occupied hexes of one hive."""

    def __init__(self) -> None:
        self.cells: dict[Hex, list[Piece]] = {}
        self.white_queen_pos: Hex | None = None
        self.black_queen_pos: Hex | None = None

    def place(self, hex_pos: Hex, piece: Piece) -> None:
        """Put ``piece`` on top of the stack at ``hex_pos``."""
        stack = self.cells.get(hex_pos)
        if stack is None:
            stack = []
            self.cells[hex_pos] = stack
        stack.append(piece)
        self._note_queen(hex_pos, piece, placed=True)

    def remove(self, hex_pos: Hex) -> Piece | None:
        """Take the top piece off ``hex_pos``. Returns ``None`` if it is empty."""
        stack = self.cells.get(hex_pos)
        if not stack:
            return None
        piece = stack.pop()
        if not stack:
            del self.cells[hex_pos]
        self._note_queen(hex_pos, piece, placed=False)
        return piece

    def get_piece_at(self, hex_pos: Hex) -> Piece | None:
        """The visible top piece, or ``None`` when the hex is empty."""
        stack = self.cells.get(hex_pos)
        if not stack:
            return None
        return stack[-1]

    def height(self, hex_pos: Hex) -> int:
        """Number of pieces stacked on ``hex_pos`` (0 when empty)."""
        stack = self.cells.get(hex_pos)
        if stack is None:
            return 0
        return len(stack)

    def get_occupied_neighbors(self, hex_pos: Hex) -> list[Hex]:
        """Neighbor hexes that contain at least one piece."""
        cells = self.cells
        return [neighbor for neighbor in hex_pos.get_neighbors() if neighbor in cells]

    def get_empty_neighbors(self, hex_pos: Hex) -> list[Hex]:
        """Neighbor hexes with no pieces."""
        cells = self.cells
        return [neighbor for neighbor in hex_pos.get_neighbors() if neighbor not in cells]

    def get_all_empty_perimeter_hexes(self) -> set[Hex]:
        """Empty hexes adjacent to at least one occupied hex."""
        cells = self.cells
        perimeter: set[Hex] = set()
        for hex_pos in cells:
            for neighbor in hex_pos.get_neighbors():
                if neighbor not in cells:
                    perimeter.add(neighbor)
        return perimeter

    def is_adjacent_to_hive(self, hex_pos: Hex, ignore_pos: Hex | None = None) -> bool:
        """Whether ``hex_pos`` touches an occupied hex, optionally ignoring one hex."""
        for neighbor in hex_pos.get_neighbors():
            if neighbor == ignore_pos:
                continue
            if neighbor in self.cells:
                return True
        return False

    def get_all_non_empty_hexes(self) -> Iterable[Hex]:
        """Every hex that currently holds a piece."""
        return self.cells.keys()

    def is_connected(self) -> bool:
        """Whether every occupied hex is in one connected group."""
        cells = self.cells
        total = len(cells)
        if total <= 1:
            return True
        start = next(iter(cells))
        seen = {start}
        queue: deque[Hex] = deque((start,))
        while queue:
            current = queue.popleft()
            for neighbor in current.get_neighbors():
                if neighbor in cells and neighbor not in seen:
                    seen.add(neighbor)
                    queue.append(neighbor)
        return len(seen) == total

    def is_hive_connected(self, hex_pos: Hex) -> bool:
        """Whether the hive stays in one piece if ``hex_pos`` is removed.

        Stacked pieces are not distinguished: the whole hex is removed. Callers
        that lift a beetle off a stack should not use this, because the hex
        stays occupied.
        """
        cells = self.cells
        if hex_pos not in cells:
            return self.is_connected()
        total = len(cells) - 1
        if total <= 1:
            return True
        start: Hex | None = None
        for candidate in cells:
            if candidate != hex_pos:
                start = candidate
                break
        if start is None:
            return True
        seen = {start}
        queue: deque[Hex] = deque((start,))
        while queue:
            current = queue.popleft()
            for neighbor in current.get_neighbors():
                if neighbor == hex_pos or neighbor not in cells or neighbor in seen:
                    continue
                seen.add(neighbor)
                queue.append(neighbor)
        return len(seen) == total

    def get_queen_pos(self, color: str) -> Hex | None:
        """Queen hex for ``"white"`` or ``"black"``."""
        if color == "white":
            return self.white_queen_pos
        if color == "black":
            return self.black_queen_pos
        return None

    def is_queen_placed(self, color: str) -> bool:
        """Whether that colour's queen is currently on the board."""
        return self.get_queen_pos(color) is not None

    def find(self, piece: Piece) -> Hex | None:
        """Hex containing ``piece``, including when it is buried in a stack."""
        for hex_pos, stack in self.cells.items():
            if piece in stack:
                return hex_pos
        return None

    def clone(self) -> Board:
        """Deep copy of the stacks. Pieces themselves are immutable."""
        copied = Board()
        copied.cells = {hex_pos: list(stack) for hex_pos, stack in self.cells.items()}
        copied.white_queen_pos = self.white_queen_pos
        copied.black_queen_pos = self.black_queen_pos
        return copied

    def format_ascii(self) -> str:
        """Pointy-top text picture. The top of a stack is printed first (``wB1/bQ``)."""
        if not self.cells:
            return "(empty hive)"
        labels = {
            hex_pos: "/".join(str(piece) for piece in reversed(stack))
            for hex_pos, stack in self.cells.items()
        }
        min_q = min(hex_pos.q for hex_pos in labels)
        max_q = max(hex_pos.q for hex_pos in labels)
        min_r = min(hex_pos.r for hex_pos in labels)
        max_r = max(hex_pos.r for hex_pos in labels)
        width = max(max(len(text) for text in labels.values()), 3)
        lines: list[str] = []
        for r in range(min_r, max_r + 1):
            indent = " " * ((r - min_r) * ((width + 1) // 2))
            row = [labels.get(Hex(q, r), "·").center(width) for q in range(min_q, max_q + 1)]
            lines.append(indent + " ".join(row))
        return "\n".join(lines)

    def simple_render(self) -> None:
        """Print :meth:`format_ascii`."""
        print(self.format_ascii())

    def pieces(self) -> Iterator[tuple[Hex, Piece]]:
        """``(hex, piece)`` for every tile, bottom of each stack first."""
        for hex_pos, stack in self.cells.items():
            for piece in stack:
                yield hex_pos, piece

    def _note_queen(self, hex_pos: Hex, piece: object, *, placed: bool) -> None:
        if not isinstance(piece, Piece) or piece.kind is not Bug.QUEEN:
            return
        pos = hex_pos if placed else None
        if piece.color is Color.WHITE:
            self.white_queen_pos = pos
        else:
            self.black_queen_pos = pos
