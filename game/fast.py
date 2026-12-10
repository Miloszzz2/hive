"""Compact search state for the same base-game rules as :class:`game.state.GameState`.

Hexes are integers, pieces are small integers, and stacks live in one dict.
That removes the ``Hex`` object traffic that dominates the reference engine.
:meth:`FastState.perft` and the differential tests must agree with the reference
and with Mzinga's published perft numbers. The reference engine stays the oracle.
"""

from __future__ import annotations

from collections import deque

from game.hex import Hex
from game.moves import PASS, Move
from game.pieces import BASE_BUGS, PLACEMENT_ORDER, SUPPLY, Bug, Color, Piece
from game.state import GameState, Result

# Axial deltas, counter-clockwise from east, matching ``game.hex.AXIAL_DELTAS``.
_AXIAL: tuple[tuple[int, int], ...] = (
    (1, 0),
    (1, -1),
    (0, -1),
    (-1, 0),
    (-1, 1),
    (0, 1),
)
_OFFSET = 48
_STRIDE = 128

KIND_QUEEN = 0
KIND_BEETLE = 1
KIND_GRASSHOPPER = 2
KIND_SPIDER = 3
KIND_ANT = 4
_KIND_OF_BUG: dict[Bug, int] = {
    Bug.QUEEN: KIND_QUEEN,
    Bug.BEETLE: KIND_BEETLE,
    Bug.GRASSHOPPER: KIND_GRASSHOPPER,
    Bug.SPIDER: KIND_SPIDER,
    Bug.ANT: KIND_ANT,
}
_BUG_OF_KIND: tuple[Bug, ...] = (
    Bug.QUEEN,
    Bug.BEETLE,
    Bug.GRASSHOPPER,
    Bug.SPIDER,
    Bug.ANT,
)
_COUNTS: tuple[int, ...] = tuple(SUPPLY[bug] for bug in _BUG_OF_KIND)
_PLACE_ORDER: tuple[int, ...] = tuple(_KIND_OF_BUG[bug] for bug in PLACEMENT_ORDER)
_COLOR_OF: tuple[Color, ...] = (Color.WHITE, Color.BLACK)

NONE = 0
WHITE_WIN = 1
BLACK_WIN = 2
DRAW = 3

# (piece, origin, dest). Origin -1 is a drop. Piece 0 is pass.
FastMove = tuple[int, int, int]
PASS_MOVE: FastMove = (0, -1, -1)


def pack(q: int, r: int) -> int:
    """Pack axial coordinates. Valid while both stay inside ``[-48, 79]``."""
    return (q + _OFFSET) + (r + _OFFSET) * _STRIDE


def unpack(key: int) -> tuple[int, int]:
    return (key % _STRIDE) - _OFFSET, (key // _STRIDE) - _OFFSET


_ORIGIN = pack(0, 0)
DELTAS: tuple[int, ...] = tuple(pack(dq, dr) - _ORIGIN for dq, dr in _AXIAL)
_DELTA_INDEX: dict[int, int] = {delta: index for index, delta in enumerate(DELTAS)}

_PIECES: list[list[list[Piece | None]]] = []
for _color in _COLOR_OF:
    _by_kind: list[list[Piece | None]] = []
    for _bug, _count in zip(_BUG_OF_KIND, _COUNTS, strict=True):
        row: list[Piece | None] = [None]
        for _number in range(1, _count + 1):
            row.append(Piece(_color, _bug, _number))
        _by_kind.append(row)
    _PIECES.append(_by_kind)


def encode(color: int, kind: int, number: int) -> int:
    return (color << 5) | (kind << 2) | number


def decode(piece_id: int) -> tuple[int, int, int]:
    return (piece_id >> 5) & 1, (piece_id >> 2) & 7, piece_id & 3


class FastState:
    """Mutable base-game position. ``apply`` / ``undo`` restore it exactly."""

    __slots__ = (
        "_undo",
        "allow_queen_first",
        "ply",
        "queen",
        "reserve",
        "result",
        "stacks",
    )

    def __init__(self, *, allow_queen_first: bool = True) -> None:
        self.allow_queen_first = allow_queen_first
        self.stacks: dict[int, list[int]] = {}
        self.reserve: list[list[int]] = [[count for count in _COUNTS] for _ in range(2)]
        self.queen = [-1, -1]
        self.ply = 0
        self.result = NONE
        self._undo: list[tuple[FastMove, int]] = []

    @classmethod
    def from_game(cls, state: GameState) -> FastState:
        """Copy a reference position. Stacks are bottom-to-top, same as the oracle."""
        fast = cls(allow_queen_first=state.allow_queen_first)
        fast.reserve = [[0, 0, 0, 0, 0], [0, 0, 0, 0, 0]]
        for color_index, color in enumerate(_COLOR_OF):
            for bug in BASE_BUGS:
                fast.reserve[color_index][_KIND_OF_BUG[bug]] = state.reserve[color][bug]
        for hex_pos, stack in state.board.cells.items():
            key = pack(hex_pos.q, hex_pos.r)
            encoded: list[int] = []
            for piece in stack:
                color_index = 0 if piece.color is Color.WHITE else 1
                encoded.append(encode(color_index, _KIND_OF_BUG[piece.kind], piece.number))
            fast.stacks[key] = encoded
        for color_index, color in enumerate(_COLOR_OF):
            queen_at = state.queen_position(color)
            fast.queen[color_index] = -1 if queen_at is None else pack(queen_at.q, queen_at.r)
        fast.ply = state.ply
        fast.result = _result_code(state.result)
        return fast

    @property
    def side(self) -> int:
        return self.ply & 1

    def is_terminal(self) -> bool:
        return self.result != NONE

    def outcome(self, color: int) -> float | None:
        """``1`` / ``0`` / ``-1`` for ``color`` (0 white, 1 black), or ``None``."""
        if self.result == NONE:
            return None
        if self.result == DRAW:
            return 0.0
        winner = 0 if self.result == WHITE_WIN else 1
        return 1.0 if winner == color else -1.0

    def height(self, key: int) -> int:
        stack = self.stacks.get(key)
        if stack is None:
            return 0
        return len(stack)

    def legal_moves(self) -> list[FastMove]:
        if self.result != NONE:
            return []
        color = self.side
        moves: list[FastMove] = []
        queen_on = self.queen[color] >= 0
        turn = self.ply // 2 + 1
        placeable = _placeable(self.reserve[color], queen_on, turn, self.allow_queen_first)
        for kind in placeable:
            number = _COUNTS[kind] - self.reserve[color][kind] + 1
            piece_id = encode(color, kind, number)
            for dest in self._placement_keys(color):
                moves.append((piece_id, -1, dest))
        if queen_on:
            self._add_slides(color, moves)
        if not moves:
            return [PASS_MOVE]
        return moves

    def apply(self, move: FastMove) -> None:
        self._undo.append((move, self.result))
        self._mutate(move)
        self.ply += 1
        self._update_result()

    def undo(self) -> None:
        move, previous = self._undo.pop()
        self.ply -= 1
        self._reverse(move)
        self.result = previous

    def as_move(self, move: FastMove) -> Move:
        """Reference-engine move with the same piece identity and coordinates."""
        piece_id, origin, dest = move
        if piece_id == 0:
            return PASS
        color, kind, number = decode(piece_id)
        piece = _PIECES[color][kind][number]
        if piece is None:
            raise ValueError(f"bad piece id {piece_id}")
        origin_hex = None if origin < 0 else Hex(*unpack(origin))
        dest_hex = None if dest < 0 else Hex(*unpack(dest))
        return Move(piece, origin_hex, dest_hex)

    def key(self) -> tuple[object, ...]:
        """Repetition identity. Ply is dropped once both queens are on the board."""
        occupied = tuple(sorted((cell, tuple(stack)) for cell, stack in self.stacks.items()))
        hands = (tuple(self.reserve[0]), tuple(self.reserve[1]))
        both = self.queen[0] >= 0 and self.queen[1] >= 0
        ply = 0 if both else self.ply
        return (self.side, ply, self.allow_queen_first, occupied, hands)

    def perft(self, depth: int) -> int:
        if depth == 0:
            return 1
        total = 0
        for move in self.legal_moves():
            self.apply(move)
            total += self.perft(depth - 1)
            self.undo()
        return total

    def _mutate(self, move: FastMove) -> None:
        piece_id, origin, dest = move
        if piece_id == 0:
            return
        color, kind, _number = decode(piece_id)
        if origin < 0:
            self.reserve[color][kind] -= 1
            self._push(dest, piece_id)
            return
        self._pop(origin)
        self._push(dest, piece_id)

    def _reverse(self, move: FastMove) -> None:
        piece_id, origin, dest = move
        if piece_id == 0:
            return
        color, kind, _number = decode(piece_id)
        self._pop(dest)
        if origin < 0:
            self.reserve[color][kind] += 1
            return
        self._push(origin, piece_id)

    def _push(self, key: int, piece_id: int) -> None:
        stack = self.stacks.get(key)
        if stack is None:
            self.stacks[key] = [piece_id]
        else:
            stack.append(piece_id)
        _color, kind, _number = decode(piece_id)
        if kind == KIND_QUEEN:
            self.queen[_color] = key

    def _pop(self, key: int) -> int:
        stack = self.stacks[key]
        piece_id = stack.pop()
        if not stack:
            del self.stacks[key]
        _color, kind, _number = decode(piece_id)
        if kind == KIND_QUEEN:
            self.queen[_color] = -1
        return piece_id

    def _update_result(self) -> None:
        white = self._surrounded(0)
        black = self._surrounded(1)
        if white and black:
            self.result = DRAW
        elif black:
            self.result = WHITE_WIN
        elif white:
            self.result = BLACK_WIN
        else:
            self.result = NONE

    def _surrounded(self, color: int) -> bool:
        queen = self.queen[color]
        if queen < 0:
            return False
        stacks = self.stacks
        return all(queen + delta in stacks for delta in DELTAS)

    def _placement_keys(self, color: int) -> list[int]:
        stacks = self.stacks
        if not stacks:
            return [_ORIGIN]
        own = False
        friendly: set[int] = set()
        enemy: set[int] = set()
        for key, stack in stacks.items():
            if not own:
                for piece_id in stack:
                    if decode(piece_id)[0] == color:
                        own = True
                        break
            if decode(stack[-1])[0] == color:
                friendly.add(key)
            else:
                enemy.add(key)
        seen: set[int] = set()
        perimeter: list[int] = []
        for key in stacks:
            for delta in DELTAS:
                neighbor = key + delta
                if neighbor in stacks or neighbor in seen:
                    continue
                seen.add(neighbor)
                perimeter.append(neighbor)
        if not own:
            return perimeter
        legal: list[int] = []
        for candidate in perimeter:
            touches_friendly = False
            touches_enemy = False
            for delta in DELTAS:
                neighbor = candidate + delta
                if neighbor in friendly:
                    touches_friendly = True
                elif neighbor in enemy:
                    touches_enemy = True
            if touches_friendly and not touches_enemy:
                legal.append(candidate)
        return legal

    def _add_slides(self, color: int, moves: list[FastMove]) -> None:
        pinned = self._cuts()
        stacks = self.stacks
        tops = [(key, stack[-1]) for key, stack in stacks.items() if decode(stack[-1])[0] == color]
        for key, piece_id in tops:
            stack = stacks[key]
            if len(stack) == 1 and key in pinned:
                continue
            self._pop(key)
            try:
                _color, kind, _number = decode(piece_id)
                for dest in self._destinations(kind, key):
                    moves.append((piece_id, key, dest))
            finally:
                self._push(key, piece_id)

    def _destinations(self, kind: int, origin: int) -> list[int]:
        if kind == KIND_QUEEN:
            return self._ground(origin)
        if kind == KIND_BEETLE:
            return self._beetle(origin)
        if kind == KIND_GRASSHOPPER:
            return self._grasshopper(origin)
        if kind == KIND_SPIDER:
            return self._spider(origin)
        return self._ant(origin)

    def _ground(self, origin: int) -> list[int]:
        stacks = self.stacks
        found: list[int] = []
        for delta in DELTAS:
            dest = origin + delta
            if dest in stacks:
                continue
            if not self._can_slide(origin, dest):
                continue
            if not self._touches(dest):
                continue
            found.append(dest)
        return found

    def _beetle(self, origin: int) -> list[int]:
        stacks = self.stacks
        found: list[int] = []
        for delta in DELTAS:
            dest = origin + delta
            if not self._can_slide(origin, dest):
                continue
            if dest not in stacks and not self._touches(dest):
                continue
            found.append(dest)
        return found

    def _grasshopper(self, origin: int) -> list[int]:
        stacks = self.stacks
        found: list[int] = []
        for delta in DELTAS:
            pos = origin + delta
            if pos not in stacks:
                continue
            for _step in range(24):
                pos += delta
                if pos not in stacks:
                    found.append(pos)
                    break
        return found

    def _spider(self, origin: int) -> list[int]:
        found: list[int] = []
        landed: set[int] = set()
        stacks = self.stacks

        def walk(current: int, left: int, seen: list[int]) -> None:
            if left == 0:
                if current not in landed:
                    landed.add(current)
                    found.append(current)
                return
            for delta in DELTAS:
                nxt = current + delta
                if nxt in stacks or nxt in seen:
                    continue
                if not self._can_slide(current, nxt) or not self._touches(nxt):
                    continue
                seen.append(nxt)
                walk(nxt, left - 1, seen)
                seen.pop()

        walk(origin, 3, [origin])
        return found

    def _ant(self, origin: int) -> list[int]:
        stacks = self.stacks
        seen = {origin}
        found: list[int] = []
        queue: deque[int] = deque((origin,))
        while queue:
            current = queue.popleft()
            for delta in DELTAS:
                nxt = current + delta
                if nxt in seen or nxt in stacks:
                    continue
                if not self._can_slide(current, nxt) or not self._touches(nxt):
                    continue
                seen.add(nxt)
                found.append(nxt)
                queue.append(nxt)
        return found

    def _can_slide(self, src: int, dst: int) -> bool:
        index = _DELTA_INDEX.get(dst - src)
        if index is None:
            return False
        gate_a = src + DELTAS[(index - 1) % 6]
        gate_b = src + DELTAS[(index + 1) % 6]
        height_src = self.height(src)
        height_dst = self.height(dst)
        height_a = self.height(gate_a)
        height_b = self.height(gate_b)
        return not (
            height_a > height_src
            and height_a > height_dst
            and height_b > height_src
            and height_b > height_dst
        )

    def _touches(self, key: int) -> bool:
        stacks = self.stacks
        return any(key + delta in stacks for delta in DELTAS)

    def _cuts(self) -> set[int]:
        cells = self.stacks
        count = len(cells)
        if count <= 2:
            return set()
        if not self._connected():
            return set(cells)
        discovery: dict[int, int] = {}
        low: dict[int, int] = {}
        parent: dict[int, int | None] = {}
        cut: set[int] = set()
        clock = 0

        def visit(hex_key: int) -> None:
            nonlocal clock
            discovery[hex_key] = low[hex_key] = clock
            clock += 1
            children = 0
            for delta in DELTAS:
                neighbor = hex_key + delta
                if neighbor not in cells:
                    continue
                if neighbor not in discovery:
                    parent[neighbor] = hex_key
                    children += 1
                    visit(neighbor)
                    if low[neighbor] < low[hex_key]:
                        low[hex_key] = low[neighbor]
                    is_root = parent[hex_key] is None
                    if is_root and children > 1:
                        cut.add(hex_key)
                    if not is_root and low[neighbor] >= discovery[hex_key]:
                        cut.add(hex_key)
                elif neighbor != parent[hex_key] and discovery[neighbor] < low[hex_key]:
                    low[hex_key] = discovery[neighbor]

        start = next(iter(cells))
        parent[start] = None
        visit(start)
        return cut

    def _connected(self) -> bool:
        cells = self.stacks
        total = len(cells)
        if total <= 1:
            return True
        start = next(iter(cells))
        seen = {start}
        queue: deque[int] = deque((start,))
        while queue:
            current = queue.popleft()
            for delta in DELTAS:
                neighbor = current + delta
                if neighbor in cells and neighbor not in seen:
                    seen.add(neighbor)
                    queue.append(neighbor)
        return len(seen) == total


def _placeable(
    reserve: list[int], queen_on: bool, turn: int, allow_queen_first: bool
) -> tuple[int, ...]:
    if not queen_on and turn >= 4:
        if reserve[KIND_QUEEN] > 0:
            return (KIND_QUEEN,)
        return ()
    kinds: list[int] = []
    for kind in _PLACE_ORDER:
        if reserve[kind] <= 0:
            continue
        if kind == KIND_QUEEN and (queen_on or (turn == 1 and not allow_queen_first)):
            continue
        kinds.append(kind)
    return tuple(kinds)


def _result_code(result: Result | None) -> int:
    if result is None:
        return NONE
    if result is Result.WHITE_WINS:
        return WHITE_WIN
    if result is Result.BLACK_WINS:
        return BLACK_WIN
    return DRAW


def move_identity(move: Move) -> tuple[object, ...]:
    """Set-friendly identity of a reference move."""
    if move.is_pass or move.piece is None:
        return ("pass",)
    origin = None if move.origin is None else (move.origin.q, move.origin.r)
    dest = None if move.dest is None else (move.dest.q, move.dest.r)
    return (move.piece.color, move.piece.kind, move.piece.number, origin, dest)


def fast_identity(move: FastMove) -> tuple[object, ...]:
    piece_id, origin, dest = move
    if piece_id == 0:
        return ("pass",)
    color, kind, number = decode(piece_id)
    origin_xy = None if origin < 0 else unpack(origin)
    dest_xy = None if dest < 0 else unpack(dest)
    return (_COLOR_OF[color], _BUG_OF_KIND[kind], number, origin_xy, dest_xy)
