"""Apply/undo, copies, rendering, and playout invariants."""

from __future__ import annotations

import random

import pytest
from game.hex import Hex
from game.notation import format_move, parse_move, parse_piece
from game.pieces import Color
from game.state import GameState
from tests.conftest import hive


def test_apply_and_undo_restore_the_opening() -> None:
    state = GameState()
    start = state.position_key()
    state.play("wQ")
    state.play("bA1 -wQ")
    assert state.reserve[Color.WHITE][parse_piece("wQ").kind] == 0
    state.undo()
    state.undo()
    assert state.position_key() == start
    assert state.game_string() == "Base;NotStarted;White[1]"


def test_climb_restores_stack_order() -> None:
    state = GameState()
    state.play("wQ")
    state.play("bQ -wQ")
    state.play("wB1 wQ-")
    state.play("bA1 -bQ")
    before = state.position_key()
    state.play("wB1 wQ")
    assert [str(piece) for piece in state.board.cells[Hex(0, 0)]] == ["wQ", "wB1"]
    state.undo()
    assert state.position_key() == before
    assert state.board.get_piece_at(Hex(1, 0)) == parse_piece("wB1")


def test_copy_is_independent() -> None:
    original = GameState()
    original.play("wS1")
    cloned = original.copy()
    cloned.play("bS1 -wS1")
    assert original.board.find(parse_piece("bS1")) is None
    assert cloned.board.find(parse_piece("bS1")) == Hex(-1, 0)
    original.undo()
    assert original.ply == 0
    assert cloned.board.find(parse_piece("wS1")) == Hex(0, 0)
    assert cloned.board.find(parse_piece("bS1")) == Hex(-1, 0)


def test_legal_moves_do_not_mutate_the_position() -> None:
    state = hive(("wQ", 0, 0), ("wA1", 1, 0), ("wB1", 1, -1), ("bQ", 0, 1))
    before = state.position_key()
    state.legal_moves()
    state.legal_move_strings()
    assert state.position_key() == before


def test_ascii_board_shows_stacks_and_rows() -> None:
    state = hive(("wQ", 0, 0), ("wB1", 0, 0), ("bQ", 1, 0), ("wA1", 0, 1))
    picture = state.board.format_ascii()
    assert "wB1/wQ" in picture
    assert "bQ" in picture
    lines = picture.splitlines()
    queen_line = next(line for line in lines if "wB1/wQ" in line)
    assert "bQ" in queen_line
    ant_index = next(index for index, line in enumerate(lines) if "wA1" in line)
    queen_index = lines.index(queen_line)
    assert ant_index > queen_index
    rendered = state.render()
    assert "White to move" in rendered
    assert "Qx0" not in rendered
    assert GameState().board.format_ascii() == "(empty hive)"


def test_random_playouts_keep_one_hive_and_undo_cleanly() -> None:
    rng = random.Random(0)
    for allow_queen_first in (True, False):
        state = GameState(allow_queen_first=allow_queen_first)
        start = state.position_key()
        played = 0
        for _ply in range(24):
            before = state.position_key()
            moves = state.legal_moves()
            assert moves
            assert state.position_key() == before
            move = rng.choice(moves)
            text = format_move(move, state.board)
            assert parse_move(text, state.board) == move
            state.apply(move)
            assert state.board.is_connected()
            if not move.is_pass and move.piece is not None:
                assert state.board.find(move.piece) == move.dest
                assert state.board.get_piece_at(move.dest) == move.piece
            played += 1
            if state.is_terminal():
                assert state.legal_moves() == []
                break
        assert played
        for _ in range(played):
            state.undo()
        assert state.position_key() == start


def test_undo_on_a_fresh_game_fails() -> None:
    with pytest.raises(IndexError):
        GameState().undo()


def test_constructed_positions_have_no_game_string() -> None:
    state = hive(("wQ", 0, 0), ("bQ", 1, 0))
    with pytest.raises(RuntimeError):
        state.game_string()
