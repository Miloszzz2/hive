"""Playable Hive position: hands, turn, result, and apply/undo.

``apply`` / ``undo`` mutate the position in place and restore it exactly, which
is the interface a later MCTS search wants. ``play`` is the checked entry point
for UHP strings. Piece movement is delegated to :mod:`game.rules`.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

from game.board import Board
from game.hex import Hex
from game.moves import PASS, Move
from game.notation import NotationError, format_move, parse_move
from game.pieces import BASE_BUGS, SUPPLY, Bug, Color, Piece
from game.rules import (
    articulation_hexes,
    destinations,
    iter_top_pieces,
    next_piece,
    placeable_kinds,
    placement_hexes,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


class IllegalMoveError(ValueError):
    """``play`` was given a syntactically valid move that the rules reject."""


class Result(StrEnum):
    """Terminal UHP game-state words.

    White wins by surrounding Black's queen. Black wins by surrounding White's
    queen, including when White walls their own queen in. Surrounding both on
    the same move is a draw. The surrounding pieces may be any colour.
    """

    WHITE_WINS = "WhiteWins"
    BLACK_WINS = "BlackWins"
    DRAW = "Draw"


class GameState:
    """One base-game position.

    ``allow_queen_first`` follows the printed rulebook when ``True`` (the
    default): the queen may be placed on turn 1 and must be placed by turn 4.
    Mzinga and the UHP examples set this to ``False``, which is what the
    published perft numbers assume.

    Placements of identical tiles use only the lowest UHP index still in hand,
    so ``wA1`` and ``wA2`` are not both listed for the same hex.
    """

    def __init__(self, *, allow_queen_first: bool = True) -> None:
        self.allow_queen_first = allow_queen_first
        self.board = Board()
        self.reserve: dict[Color, dict[Bug, int]] = {
            color: {bug: SUPPLY[bug] for bug in BASE_BUGS} for color in (Color.WHITE, Color.BLACK)
        }
        self.ply = 0
        self.result: Result | None = None
        self.history: list[str] = []
        self._undo_stack: list[Move] = []

    @classmethod
    def from_stacks(
        cls,
        stacks: Mapping[Hex, list[Piece]],
        *,
        to_move: Color = Color.WHITE,
        turn: int = 1,
        allow_queen_first: bool = True,
    ) -> GameState:
        """Build a mid-game position directly from stacks.

        ``turn`` is the 1-based turn number of the player about to move (the
        same number UHP writes in ``White[4]``). Reserves are the full supply
        minus the tiles in ``stacks``. The result is a position, not a UHP
        game string: there is no move history to replay. ``stacks`` keys are
        :class:`~game.hex.Hex` values.
        """
        if turn < 1:
            raise ValueError("turn numbers start at 1")
        state = cls(allow_queen_first=allow_queen_first)
        for key, stack in stacks.items():
            if not isinstance(key, Hex):
                raise TypeError("stack coordinates must be Hex values")
            for piece in stack:
                state.board.place(key, piece)
                remaining = state.reserve[piece.color][piece.kind] - 1
                if remaining < 0:
                    raise ValueError(f"too many {piece.color.label} {piece.kind.name.lower()}s")
                state.reserve[piece.color][piece.kind] = remaining
        if to_move is Color.WHITE:
            state.ply = (turn - 1) * 2
        else:
            state.ply = (turn - 1) * 2 + 1
        state.result = state.compute_result()
        return state

    @classmethod
    def from_game_string(cls, text: str, *, allow_queen_first: bool = True) -> GameState:
        """Replay a UHP game string from the start.

        The stored status word is not trusted; the result is recomputed. The
        turn word is checked against the position the moves actually produce.
        """
        parts = [part.strip() for part in text.split(";")]
        if len(parts) < 3:
            raise NotationError("a game string needs a type, a status, and a turn")
        game_type, status_word, turn_word, *moves = parts
        if game_type != "Base":
            raise NotationError(f"only the base game is implemented, not {game_type!r}")
        state = cls(allow_queen_first=allow_queen_first)
        for move_text in moves:
            state.play(move_text)
        expected_turn = f"{state.color_to_move.label}[{state.turn_number}]"
        if turn_word != expected_turn:
            raise NotationError(
                f"turn word {turn_word} does not match {expected_turn} after replay"
            )
        expected_status = _status_word(state)
        if status_word != expected_status:
            raise NotationError(
                f"status {status_word} does not match {expected_status} after replay"
            )
        return state

    @property
    def color_to_move(self) -> Color:
        if self.ply % 2 == 0:
            return Color.WHITE
        return Color.BLACK

    @property
    def turn_number(self) -> int:
        """1-based count of the current player's turn, as in UHP ``White[4]``."""
        return self.ply // 2 + 1

    def queen_position(self, color: Color) -> Hex | None:
        """Hex of ``color``'s queen, or ``None`` when she is still in hand.

        The queen stays on that hex while a beetle stands on her. Being buried
        does not surround her; the six neighboring hexes do.
        """
        if color is Color.WHITE:
            return self.board.white_queen_pos
        return self.board.black_queen_pos

    def compute_result(self) -> Result | None:
        """Winner from the queens currently on the board. ``None`` while both are free."""
        white_surrounded = self._queen_surrounded(Color.WHITE)
        black_surrounded = self._queen_surrounded(Color.BLACK)
        if white_surrounded and black_surrounded:
            return Result.DRAW
        if black_surrounded:
            return Result.WHITE_WINS
        if white_surrounded:
            return Result.BLACK_WINS
        return None

    def is_terminal(self) -> bool:
        """Whether a queen has been surrounded. A forced pass is not terminal."""
        return self.result is not None

    def outcome(self, color: Color) -> float | None:
        """``1`` win, ``0`` draw, ``-1`` loss for ``color``, or ``None`` if unfinished."""
        if self.result is None:
            return None
        if self.result is Result.DRAW:
            return 0.0
        winner = Color.WHITE if self.result is Result.WHITE_WINS else Color.BLACK
        if winner is color:
            return 1.0
        return -1.0

    def legal_moves(self) -> list[Move]:
        """Every legal move for the player to move.

        A finished game contributes nothing (not even a pass). A player who
        cannot place or move must pass, and that pass is the only move.
        """
        if self.result is not None:
            return []

        color = self.color_to_move
        moves: list[Move] = []
        queen_on_board = self.queen_position(color) is not None
        for kind in placeable_kinds(
            self.reserve[color],
            queen_placed=queen_on_board,
            turn_number=self.turn_number,
            allow_queen_first=self.allow_queen_first,
        ):
            piece = next_piece(color, kind, self.reserve[color][kind])
            for dest in placement_hexes(self.board, color):
                moves.append(Move(piece, None, dest))

        if queen_on_board:
            moves.extend(self._movement_moves(color))

        if not moves:
            return [PASS]
        return moves

    def legal_move_strings(self) -> list[str]:
        """UHP spellings of :meth:`legal_moves`, in the same order."""
        board = self.board
        return [format_move(move, board) for move in self.legal_moves()]

    def is_legal(self, move: Move) -> bool:
        return move in self.legal_moves()

    def play(self, text: str) -> None:
        """Parse a UHP move, reject it when it is illegal, and apply it."""
        move = parse_move(text, self.board)
        if not self.is_legal(move):
            raise IllegalMoveError(text.strip())
        self.apply(move)

    def apply(self, move: Move, *, record: bool = True) -> None:
        """Play ``move`` without checking it against :meth:`legal_moves`.

        Search code should only pass moves that were just generated. When
        ``record`` is true, the canonical UHP spelling is stored for
        :meth:`game_string`. Perft-style enumeration can skip that allocation.
        """
        recorded = format_move(move, self.board) if record else ""
        self._mutate(move)
        self._undo_stack.append(move)
        self.history.append(recorded)
        self.ply += 1
        self.result = self.compute_result()

    def undo(self) -> None:
        """Reverse the last :meth:`apply` or :meth:`play`."""
        if not self._undo_stack:
            raise IndexError("no moves to undo")
        move = self._undo_stack.pop()
        self.history.pop()
        self.ply -= 1
        self._reverse(move)
        self.result = self.compute_result()

    def copy(self) -> GameState:
        """Independent copy. Further applies on either state do not affect the other."""
        cloned = GameState(allow_queen_first=self.allow_queen_first)
        cloned.board = self.board.clone()
        cloned.reserve = {color: dict(counts) for color, counts in self.reserve.items()}
        cloned.ply = self.ply
        cloned.result = self.result
        cloned.history = list(self.history)
        cloned._undo_stack = list(self._undo_stack)
        return cloned

    def position_key(self) -> tuple[object, ...]:
        """Stable, process-independent identity of this position.

        Coordinates are translated so the minimum ``q`` and ``r`` are zero.
        Rotations are distinct: the opening placement fixes an orientation, but
        later moves can drift, and translation does not change the rules.
        Includes the ply, because the queen-placement deadline depends on it.
        """
        cells = self.board.cells
        if cells:
            min_q = min(hex_pos.q for hex_pos in cells)
            min_r = min(hex_pos.r for hex_pos in cells)
        else:
            min_q = 0
            min_r = 0
        stacks: list[tuple[object, ...]] = []
        for hex_pos in sorted(cells, key=lambda item: (item.q, item.r)):
            stack = tuple(
                (piece.color.value, piece.kind.value, piece.number) for piece in cells[hex_pos]
            )
            stacks.append((hex_pos.q - min_q, hex_pos.r - min_r, stack))
        hands: list[tuple[object, ...]] = []
        for color in (Color.WHITE, Color.BLACK):
            for bug in BASE_BUGS:
                hands.append((color.value, bug.value, self.reserve[color][bug]))
        result = "" if self.result is None else self.result.value
        return (
            self.color_to_move.value,
            self.ply,
            self.allow_queen_first,
            result,
            tuple(stacks),
            tuple(hands),
        )

    def game_string(self) -> str:
        """UHP game string of a game that was played from the opening.

        Positions built with :meth:`from_stacks` have no history, so they cannot
        be serialized this way. The protocol's game string is a move list, not
        a board dump.
        """
        if len(self.history) != self.ply:
            raise RuntimeError(
                "this position was not produced by playing from the start, "
                "so it has no UHP move history"
            )
        status = _status_word(self)
        turn = f"{self.color_to_move.label}[{self.turn_number}]"
        body = f"Base;{status};{turn}"
        if self.history:
            body += ";" + ";".join(self.history)
        return body

    def render(self) -> str:
        """Status line, reserves, and an ASCII hive."""
        if self.result is None:
            header = f"{self.color_to_move.label} to move (turn {self.turn_number})"
        else:
            header = f"{self.result.value} ({self.color_to_move.label} to move)"
        hands = []
        for color in (Color.WHITE, Color.BLACK):
            parts = [
                f"{bug.value}x{self.reserve[color][bug]}"
                for bug in BASE_BUGS
                if self.reserve[color][bug]
            ]
            label = " ".join(parts) if parts else "(none)"
            hands.append(f"{color.label}: {label}")
        return "\n".join([header, *hands, self.board.format_ascii()])

    def __str__(self) -> str:
        return self.render()

    def _movement_moves(self, color: Color) -> list[Move]:
        pinned = articulation_hexes(self.board)
        moves: list[Move] = []
        # Snapshot first: generating a move lifts the piece off the board.
        tops = list(iter_top_pieces(self.board, color))
        for hex_pos, piece in tops:
            if len(self.board.cells[hex_pos]) == 1 and hex_pos in pinned:
                continue
            removed = self.board.remove(hex_pos)
            if removed != piece:
                if removed is not None:
                    self.board.place(hex_pos, removed)
                raise RuntimeError(f"expected {piece} on top at {hex_pos}")
            try:
                for dest in destinations(self.board, piece.kind, hex_pos):
                    moves.append(Move(piece, hex_pos, dest))
            finally:
                self.board.place(hex_pos, removed)
        return moves

    def _mutate(self, move: Move) -> None:
        if move.is_pass or move.piece is None or move.dest is None:
            return
        piece = move.piece
        if move.origin is None:
            if self.board.height(move.dest) != 0:
                raise IllegalMoveError(f"cannot place {piece} onto an occupied hex")
            remaining = self.reserve[piece.color][piece.kind]
            if remaining <= 0:
                raise IllegalMoveError(f"no {piece.kind.name.lower()} left in hand")
            self.board.place(move.dest, piece)
            self.reserve[piece.color][piece.kind] = remaining - 1
            return
        removed = self.board.remove(move.origin)
        if removed != piece:
            if removed is not None:
                self.board.place(move.origin, removed)
            raise IllegalMoveError(f"{piece} is not on top at {move.origin}")
        self.board.place(move.dest, removed)

    def _reverse(self, move: Move) -> None:
        if move.is_pass or move.piece is None or move.dest is None:
            return
        piece = move.piece
        removed = self.board.remove(move.dest)
        if removed != piece:
            if removed is not None:
                self.board.place(move.dest, removed)
            raise RuntimeError(f"undo lost track of {piece}")
        if move.origin is None:
            self.reserve[piece.color][piece.kind] += 1
            return
        self.board.place(move.origin, removed)

    def _queen_surrounded(self, color: Color) -> bool:
        pos = self.queen_position(color)
        if pos is None:
            return False
        cells = self.board.cells
        return all(neighbor in cells for neighbor in pos.get_neighbors())


def _status_word(state: GameState) -> str:
    if state.result is Result.WHITE_WINS:
        return "WhiteWins"
    if state.result is Result.BLACK_WINS:
        return "BlackWins"
    if state.result is Result.DRAW:
        return "Draw"
    if state.ply == 0:
        return "NotStarted"
    return "InProgress"
