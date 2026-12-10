"""Universal Hive Protocol move strings.

The grammar implemented here is the MoveString from the UHP draft
(https://github.com/jonthysell/Mzinga/wiki/UniversalHiveProtocol):

* ``pass``
* ``wS1`` for White's opening placement (the piece is put at the origin)
* ``bS1 wS1/`` relative to a piece already on the board
* ``wB1 bQ`` to climb onto the piece named (no direction character)

Direction characters sit on the side of the reference piece where the
destination lies, as if the reference token were the piece:

.. code-block:: text

       \\   /
       - P -
       /   \\

``wS1/`` is the top-right edge, ``wS1-`` the right edge, ``wS1\\`` the
bottom-right edge, ``/wS1`` the bottom-left edge, ``-wS1`` the left edge,
and ``\\wS1`` the top-left edge. Several strings can name one physical move;
:func:`format_move` picks one deterministic reference.
"""

from __future__ import annotations

import re

from game.board import Board
from game.hex import Hex
from game.moves import PASS, Move
from game.pieces import EXPANSION_BUGS, SUPPLY, Bug, Color, Piece

_PIECE_RE = re.compile(r"^([wb])([QSBGAMLP])(\d*)$")

# (delta q, delta r) for a direction character written before the reference.
_PREFIX_DELTA: dict[str, tuple[int, int]] = {
    "\\": (0, -1),  # top-left / northwest
    "-": (-1, 0),  # left / west
    "/": (-1, 1),  # bottom-left / southwest
}

# Direction character written after the reference.
_SUFFIX_DELTA: dict[str, tuple[int, int]] = {
    "/": (1, -1),  # top-right / northeast
    "-": (1, 0),  # right / east
    "\\": (0, 1),  # bottom-right / southeast
}

_DELTA_PREFIX: dict[tuple[int, int], str] = {
    delta: symbol for symbol, delta in _PREFIX_DELTA.items()
}
_DELTA_SUFFIX: dict[tuple[int, int], str] = {
    delta: symbol for symbol, delta in _SUFFIX_DELTA.items()
}

_BUG_BY_LETTER: dict[str, Bug] = {bug.value: bug for bug in Bug}


class NotationError(ValueError):
    """A move string is not valid UHP, or it names a piece the engine cannot play."""


def parse_piece(token: str) -> Piece:
    """Parse ``wQ``, ``bA1``, ``wS2``, ..."""
    match = _PIECE_RE.fullmatch(token.strip())
    if match is None:
        raise NotationError(f"not a piece name: {token!r}")
    color = Color.WHITE if match.group(1) == "w" else Color.BLACK
    kind = _BUG_BY_LETTER[match.group(2)]
    raw_number = match.group(3)
    if kind in EXPANSION_BUGS:
        raise NotationError(f"{kind.name.lower()} is not implemented (expansion piece)")
    if kind is Bug.QUEEN:
        if raw_number:
            raise NotationError("the queen is written wQ or bQ, without an index")
        return Piece(color, kind, 1)
    if not raw_number:
        example = f"{color.value}{kind.value}1"
        raise NotationError(f"{kind.value} pieces need an index, for example {example}")
    number = int(raw_number)
    maximum = SUPPLY[kind]
    if not 1 <= number <= maximum:
        raise NotationError(f"{color.value}{kind.value}{number} is outside 1..{maximum}")
    return Piece(color, kind, number)


def parse_move(text: str, board: Board) -> Move:
    """Parse one UHP move against the current board.

    The returned origin is ``None`` when the piece is still in hand. Legality
    (placement rules, movement, whose turn) is not checked here.
    """
    stripped = text.strip()
    if not stripped:
        raise NotationError("empty move")
    if stripped.lower() == "pass":
        return PASS

    parts = stripped.split()
    piece = parse_piece(parts[0])
    origin = board.find(piece)

    if len(parts) == 1:
        if origin is not None:
            raise NotationError(f"{piece} is already on the board; a destination is required")
        if board.cells:
            raise NotationError("a bare piece name is only the opening placement")
        return Move(piece, None, Hex(0, 0))
    if len(parts) != 2:
        raise NotationError(f"expected 'piece' or 'piece destination', got {text!r}")

    ref_token, symbol, is_prefix = _split_destination(parts[1])
    reference = parse_piece(ref_token)
    ref_hex = board.find(reference)
    if ref_hex is None:
        raise NotationError(f"reference {reference} is not on the board")
    if symbol is None:
        dest = ref_hex
    else:
        table = _PREFIX_DELTA if is_prefix else _SUFFIX_DELTA
        dq, dr = table[symbol]
        dest = Hex(ref_hex.q + dq, ref_hex.r + dr)
    return Move(piece, origin, dest)


def format_move(move: Move, board: Board) -> str:
    """Canonical UHP string for ``move`` on ``board`` (before the move is played)."""
    if move.is_pass or move.piece is None or move.dest is None:
        return "pass"
    piece = move.piece
    dest = move.dest
    if not board.cells and move.origin is None:
        return str(piece)

    stack = board.cells.get(dest)
    if stack:
        reference = _reference_on_stack(stack, piece)
        return f"{piece} {reference}"

    ref_piece, ref_hex = _pick_reference(board, move)
    delta = (dest.q - ref_hex.q, dest.r - ref_hex.r)
    suffix = _DELTA_SUFFIX.get(delta)
    if suffix is not None:
        return f"{piece} {ref_piece}{suffix}"
    prefix = _DELTA_PREFIX.get(delta)
    if prefix is None:
        raise NotationError(f"destination {dest} is not adjacent to reference {ref_piece}")
    return f"{piece} {prefix}{ref_piece}"


def _split_destination(token: str) -> tuple[str, str | None, bool]:
    """Return ``(piece token, direction character or None, character is a prefix)``."""
    if token[0] in _PREFIX_DELTA:
        return token[1:], token[0], True
    if token[-1] in _SUFFIX_DELTA:
        return token[:-1], token[-1], False
    return token, None, False


def _reference_on_stack(stack: list[Piece], moving: Piece) -> Piece:
    for candidate in reversed(stack):
        if candidate != moving:
            return candidate
    raise NotationError("nowhere to climb: the destination stack is only the moving piece")


def _pick_reference(board: Board, move: Move) -> tuple[Piece, Hex]:
    """A piece adjacent to the destination, preferring anything but the mover."""
    if move.dest is None or move.piece is None:
        raise NotationError("cannot notate a pass relative to the hive")
    fallback: tuple[Piece, Hex] | None = None
    for neighbor in move.dest.get_neighbors():
        stack = board.cells.get(neighbor)
        if not stack:
            continue
        for candidate in reversed(stack):
            if candidate != move.piece:
                return candidate, neighbor
            if fallback is None:
                fallback = (candidate, neighbor)
    if fallback is not None:
        return fallback
    raise NotationError("no reference piece adjacent to the destination")
