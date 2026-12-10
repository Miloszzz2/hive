"""Hive rules engine.

Stage 1 of the project: the base game (Queen, Beetle, Grasshopper, Spider,
Soldier Ant), UHP move strings, and apply/undo suitable for search.
"""

from game.board import Board
from game.hex import Hex
from game.moves import PASS, Move
from game.notation import NotationError, format_move, parse_move
from game.perft import perft
from game.pieces import Bug, Color, Piece
from game.state import GameState, IllegalMoveError, Result

__all__ = [
    "PASS",
    "Board",
    "Bug",
    "Color",
    "GameState",
    "Hex",
    "IllegalMoveError",
    "Move",
    "NotationError",
    "Piece",
    "Result",
    "format_move",
    "parse_move",
    "perft",
]

__version__ = "0.2.0"
