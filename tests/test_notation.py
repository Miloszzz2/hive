"""UHP move strings, from the protocol examples and the six edge indicators."""

from __future__ import annotations

import pytest
from game.hex import Hex
from game.notation import NotationError, format_move, parse_move, parse_piece
from game.pieces import Bug, Color
from game.state import GameState, IllegalMoveError

SPEC_GAME = "Base;InProgress;White[3];wS1;bG1 -wS1;wA1 wS1/;bG2 /bG1"

# Spec table: where Black's first spider sits relative to an opening white spider.
EDGE_CASES = {
    "bS1 wS1/": Hex(1, -1),  # top right
    "bS1 wS1-": Hex(1, 0),  # right
    "bS1 wS1\\": Hex(0, 1),  # bottom right
    "bS1 /wS1": Hex(-1, 1),  # bottom left
    "bS1 -wS1": Hex(-1, 0),  # left
    "bS1 \\wS1": Hex(0, -1),  # top left
}


def test_opening_validmoves_match_the_uhp_example_under_mzinga_rules() -> None:
    state = GameState(allow_queen_first=False)
    assert state.legal_move_strings() == ["wS1", "wB1", "wG1", "wA1"]
    assert state.game_string() == "Base;NotStarted;White[1]"


def test_official_opening_also_offers_the_queen() -> None:
    state = GameState()
    assert state.legal_move_strings() == ["wS1", "wB1", "wG1", "wA1", "wQ"]


def test_each_edge_indicator_lands_on_the_spec_neighbor() -> None:
    state = GameState(allow_queen_first=False)
    state.play("wS1")
    spider_moves = {text for text in state.legal_move_strings() if text.startswith("bS1 ")}
    assert spider_moves == set(EDGE_CASES)
    for text, dest in EDGE_CASES.items():
        move = parse_move(text, state.board)
        assert move.dest == dest
        assert move.origin is None
        assert format_move(move, state.board) == text


def test_spec_game_string_roundtrips_and_places_pieces() -> None:
    state = GameState.from_game_string(SPEC_GAME)
    assert state.game_string() == SPEC_GAME
    assert state.board.find(parse_piece("wS1")) == Hex(0, 0)
    assert state.board.find(parse_piece("bG1")) == Hex(-1, 0)
    assert state.board.find(parse_piece("wA1")) == Hex(1, -1)
    assert state.board.find(parse_piece("bG2")) == Hex(-2, 1)
    assert state.color_to_move is Color.WHITE
    assert state.turn_number == 3


def test_climb_has_no_direction_character() -> None:
    state = GameState()
    for text in ("wQ", "bQ -wQ", "wB1 wQ-", "bA1 -bQ"):
        state.play(text)
    climb = next(
        move for move in state.legal_moves() if move.dest == Hex(0, 0) and not move.is_placement
    )
    assert format_move(climb, state.board) == "wB1 wQ"
    state.play("wB1 wQ")
    assert state.board.get_piece_at(Hex(0, 0)) == parse_piece("wB1")
    assert state.board.cells[Hex(0, 0)][0] == parse_piece("wQ")


def test_pass_spelling() -> None:
    assert parse_move("pass", GameState().board).is_pass
    assert parse_move("  PASS ", GameState().board).is_pass


@pytest.mark.parametrize(
    "text",
    ["", "wA", "wA4", "wQ1", "wM", "bL1", "wP", "wS1 nowhere", "wS1 wS1"],
)
def test_rejected_spellings(text: str) -> None:
    state = GameState(allow_queen_first=False)
    state.play("wA1")
    with pytest.raises(NotationError):
        parse_move(text, state.board)


def test_mzinga_rejects_a_first_turn_queen_and_official_rules_accept_it() -> None:
    mzinga = GameState(allow_queen_first=False)
    with pytest.raises(IllegalMoveError):
        mzinga.play("wQ")
    official = GameState()
    official.play("wQ")
    assert official.board.find(parse_piece("wQ")) == Hex(0, 0)


def test_second_index_is_not_playable_while_the_first_is_in_hand() -> None:
    state = GameState(allow_queen_first=False)
    with pytest.raises(IllegalMoveError):
        state.play("wS2")
    state.play("wS1")
    state.play("bS1 -wS1")
    state.play("wS2 wS1-")
    assert state.board.find(parse_piece("wS2")) == Hex(1, 0)


def test_piece_names() -> None:
    queen = parse_piece("wQ")
    assert queen.color is Color.WHITE
    assert queen.kind is Bug.QUEEN
    assert str(queen) == "wQ"
    assert str(parse_piece("bG3")) == "bG3"
