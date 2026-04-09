from collections import deque
from typing import List, Dict, Optional, Set

from hex import Hex


class Board:
    def __init__(self) -> None:
        """Dictionary: Hex -> list of pieces (stack)"""
        self.cells: Dict[Hex, List] = {}
        self.white_queen_pos: Optional[Hex] = None
        self.black_queen_pos: Optional[Hex] = None

    def place(self, hex_pos: Hex, piece) -> None:
        """Places a piece on top of the stack at the given position."""
        if hex_pos not in self.cells:
            self.cells[hex_pos] = []
        self.cells[hex_pos].append(piece)

        # Track queen positions
        from pieces import Queen
        if isinstance(piece, Queen):
            if piece.color == "white":
                self.white_queen_pos = hex_pos
            elif piece.color == "black":
                self.black_queen_pos = hex_pos

    def remove(self, hex_pos: Hex):
        """Removes the top piece from the stack at the given position and returns it."""
        if hex_pos in self.cells:
            piece = self.cells[hex_pos].pop()
            if not self.cells[hex_pos]:
                del self.cells[hex_pos]

            # Track queen positions
            from pieces import Queen
            if isinstance(piece, Queen):
                if piece.color == "white":
                    self.white_queen_pos = None
                elif piece.color == "black":
                    self.black_queen_pos = None

            return piece
        return None

    def get_piece_at(self, hex_pos: Hex):
        """Returns the visible piece on top (important for game rules)."""
        stack = self.cells.get(hex_pos)
        return stack[-1] if stack else None

    def get_occupied_neighbors(self, hex_pos: Hex) -> List[Hex]:
        """Returns a list of Hex objects with pieces around the given position."""
        return [n for n in hex_pos.get_neighbors() if n in self.cells]

    def get_empty_neighbors(self, hex_pos: Hex) -> List[Hex]:
        """Returns a list of empty positions around the given position (key for movement)."""
        return [n for n in hex_pos.get_neighbors() if n not in self.cells]

    def simple_render(self) -> None:
        """Prints a basic text-based representation of the board state to the console."""
        qs: List[int] = [h.q for h in self.cells.keys()]
        rs: List[int] = [h.r for h in self.cells.keys()]

        for r in range(min(rs), max(rs) + 1):
            # Indentation for every other row (hex simulation)
            row_str: str = "  " * (r % 2)
            for q in range(min(qs), max(qs) + 1):
                h: Hex = Hex(q, r)
                p = self.get_piece_at(h)
                char: str = p[0] if p else "."
                row_str += f"({char:^3}) "  # ( Q ) or ( . )
            print(row_str)

    def get_all_empty_perimeter_hexes(self) -> Set[Hex]:
        """ Get all hexes around the hive (occupied and empty) for potential moves. """
        occupied_hexes: Set[Hex] = set(self.cells.keys())
        perimeter: Set[Hex] = set()
        for hex_pos in occupied_hexes:
            for neighbor in hex_pos.get_neighbors():
                if neighbor not in occupied_hexes:
                    perimeter.add(neighbor)
        return perimeter

    def is_adjacent_to_hive(self, hex_pos: Hex, ignore_pos: Optional[Hex] = None) -> bool:
        """
        Check if the given hex position is adjacent to the hive (has at least one occupied neighbor),
        while optionally ignoring a specific position (useful for sliding rules).
        """
        neighbors: List[Hex] = hex_pos.get_neighbors()
        for n in neighbors:
            if n in self.cells and n != ignore_pos:
                return True
        return False

    def get_all_non_empty_hexes(self):
        """Returns all hex positions that currently contain at least one piece."""
        return self.cells.keys()

    def is_hive_connected(self, hex_pos: Hex) -> bool:
        """
        Checks if the hive remains connected (a single group) if a piece at hex_pos is removed.
        Uses BFS to verify connectivity of all remaining pieces.
        """
        all_remaining: List[Hex] = [h for h in self.get_all_non_empty_hexes() if h != hex_pos]

        if len(all_remaining) <= 1:
            return True

        q: deque = deque()
        visited: Set[Hex] = set()

        start_hex: Hex = all_remaining[0]
        q.append(start_hex)
        visited.add(start_hex)

        while q:
            current_hex: Hex = q.popleft()

            neighbors: List[Hex] = self.get_occupied_neighbors(current_hex)

            for n in neighbors:
                if n not in visited and n != hex_pos:
                    visited.add(n)
                    q.append(n)

        return len(visited) == len(all_remaining)

    def get_queen_pos(self, color: str) -> Optional[Hex]:
        """Get the position of a queen by color ('white' or 'black')."""
        if color == "white":
            return self.white_queen_pos
        elif color == "black":
            return self.black_queen_pos
        return None

    def is_queen_placed(self, color: str) -> bool:
        """Check if a queen of given color is placed on the board."""
        return self.get_queen_pos(color) is not None
