from collections import deque
from typing import List, Set, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from board import Board

from hex import Hex


class Piece:
    def __init__(self, name: str, color: str, position: Optional[Hex] = None) -> None:
        self.name: str = name
        self.color: str = color
        self.position: Optional[Hex] = position

    def can_slide(self, board: "Board", from_hex: Hex, to_hex: Hex) -> bool:
        if board.get_piece_at(to_hex) is not None:
            return False

        if to_hex not in from_hex.get_neighbors():
            return False

        neighbors_from: Set[Hex] = set(from_hex.get_neighbors())
        neighbors_to: Set[Hex] = set(to_hex.get_neighbors())
        shared_neighbors: Set[Hex] = neighbors_from.intersection(neighbors_to)

        occupied_count: int = 0
        for n in shared_neighbors:
            if board.get_piece_at(n) is not None and n != self.position:
                occupied_count += 1

        return occupied_count < 2

    def __repr__(self) -> str:
        return f"{self.color[0].upper()}:{self.name[0]}"


class Queen(Piece):
    def __init__(self, color: str, position: Optional[Hex] = None) -> None:
        super().__init__("Queen", color, position)

    def can_slide(self, board: "Board", from_hex: Hex, to_hex: Hex) -> bool:
        if not super().can_slide(board, from_hex, to_hex):
            return False

        # Queen must stay adjacent to the hive (considering current piece position)
        if not board.is_adjacent_to_hive(to_hex, ignore_pos=from_hex):
            return False

        return True

    def possible_moves(self, board: "Board") -> List[Hex]:
        """Queen can move to any adjacent empty hex, but must be able to slide there."""
        if self.position is None:
            return []

        if not board.is_hive_connected(self.position):
            return []

        return [h for h in self.position.get_neighbors() if self.can_slide(board, self.position, h)]

    def is_surrounded(self, board: "Board") -> bool:
        """Check if queen is surrounded by 6 occupied neighbors (cannot move)."""
        if self.position is None:
            return False
        occupied_neighbors: List[Hex] = board.get_occupied_neighbors(self.position)
        return len(occupied_neighbors) == 6


class Ant(Piece):
    def __init__(self, color: str, position: Optional[Hex] = None) -> None:
        super().__init__("Ant", color, position)

    def can_slide(self, board: "Board", from_hex: Hex, to_hex: Hex) -> bool:
        """Check if ant can slide one step to an adjacent hex."""
        if to_hex in board.get_all_non_empty_hexes():
            return False

        if to_hex not in from_hex.get_neighbors():
            return False

        # Check sliding rule: no more than 1 occupied shared neighbor
        # Ignore the ant's current position (it's conceptually "lifted" during movement)
        neighbors_from: Set[Hex] = set(from_hex.get_neighbors())
        neighbors_to: Set[Hex] = set(to_hex.get_neighbors())
        shared_neighbors: Set[Hex] = neighbors_from.intersection(neighbors_to)

        occupied_count: int = sum(1 for n in shared_neighbors
                             if n in board.get_all_non_empty_hexes() and n != self.position)
        if occupied_count >= 2:
            return False

        # Destination must be adjacent to the hive (have at least one occupied neighbor)
        # Ignore the ant's current position
        if not board.is_adjacent_to_hive(to_hex, ignore_pos=self.position):
            return False

        return True

    def possible_moves(self, board: "Board") -> List[Hex]:
        """Ant can move around the hive perimeter using repeated 1-step slides."""
        if self.position is None:
            return []

        # The ant cannot move if removing it would break the one-hive rule.
        if not board.is_hive_connected(self.position):
            return []

        visited: Set[Hex] = set()
        queue: deque = deque()

        # Start BFS from neighbors of current position
        for neighbor in self.position.get_neighbors():
            if self.can_slide(board, self.position, neighbor):
                visited.add(neighbor)
                queue.append(neighbor)

        # BFS to find all reachable positions on the perimeter
        while queue:
            current: Hex = queue.popleft()
            for neighbor in current.get_neighbors():
                if neighbor in visited:
                    continue
                if self.can_slide(board, current, neighbor):
                    visited.add(neighbor)
                    queue.append(neighbor)

        return list(visited)
