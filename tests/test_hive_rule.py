"""One Hive, placement, the queen deadline, pass, and how the game ends."""

from __future__ import annotations

from game.hex import Hex
from game.notation import parse_piece
from game.pieces import Bug, Color
from game.rules import placement_hexes
from game.state import GameState, Result
from tests.conftest import hive, moving


def test_a_bridge_piece_cannot_move() -> None:
    state = hive(("bA1", -1, 0), ("wQ", 0, 0), ("bA2", 1, 0))
    assert moving(state, "wQ") == set()
    # The ants are leaves, so Black could move them once the black queen is down.
    assert state.legal_moves()[0].is_pass


def test_beetle_on_top_of_a_bridge_can_move_and_the_piece_below_cannot() -> None:
    covered = hive(
        ("bA1", -1, 0),
        ("wQ", 0, 0),
        ("wB1", 0, 0),
        ("bA2", 1, 0),
    )
    assert moving(covered, "wB1")
    assert moving(covered, "wQ") == set()

    bridge = hive(
        ("bA1", -1, 0),
        ("wB1", 0, 0),
        ("bA2", 1, 0),
        ("wQ", 0, 1),
    )
    assert moving(bridge, "wB1") == set()
    assert moving(bridge, "wQ")


def test_no_moves_before_your_queen_is_placed() -> None:
    state = hive(("wA1", 0, 0), ("bA1", -1, 0), turn=2)
    moves = state.legal_moves()
    assert moves
    assert all(move.is_placement for move in moves)
    assert any(move.piece is not None and move.piece.kind is Bug.QUEEN for move in moves)


def test_queen_is_required_on_the_fourth_turn() -> None:
    state = GameState()
    for _ in range(3):
        for _side in range(2):
            placements = [
                move
                for move in state.legal_moves()
                if move.is_placement and move.piece is not None and move.piece.kind is not Bug.QUEEN
            ]
            assert placements, state.render()
            state.apply(placements[0])
    assert state.color_to_move is Color.WHITE
    assert state.turn_number == 4
    moves = state.legal_moves()
    assert moves
    assert all(
        move.is_placement and move.piece is not None and move.piece.kind is Bug.QUEEN
        for move in moves
    )


def test_mzinga_opening_still_allows_the_queen_on_turn_two() -> None:
    state = GameState(allow_queen_first=False)
    state.play("wS1")
    state.play("bS1 -wS1")
    kinds = [move.piece.kind for move in state.legal_moves() if move.piece is not None]
    assert Bug.QUEEN in kinds


def test_first_placement_may_touch_the_opponent_and_later_ones_may_not() -> None:
    state = GameState(allow_queen_first=False)
    state.play("wA1")
    black = placement_hexes(state.board, Color.BLACK)
    assert set(black) == set(Hex(0, 0).get_neighbors())
    state.play("bA1 -wA1")
    white = placement_hexes(state.board, Color.WHITE)
    assert white
    for dest in white:
        neighbors = set(dest.get_neighbors())
        assert Hex(0, 0) in neighbors
        assert Hex(-1, 0) not in neighbors


def test_a_beetle_on_top_gives_the_stack_its_colour_for_placement() -> None:
    state = hive(("bQ", 0, 0), ("wB1", 0, 0), ("wQ", 1, 0))
    # The buried black queen does not count as a black piece to place beside,
    # and the white beetle makes every adjacent empty hex friendly for White.
    friendly = (set(Hex(0, 0).get_neighbors()) | set(Hex(1, 0).get_neighbors())) - {
        Hex(0, 0),
        Hex(1, 0),
    }
    assert placement_hexes(state.board, Color.BLACK) == []
    assert set(placement_hexes(state.board, Color.WHITE)) == friendly


def test_pass_when_nothing_else_is_legal_then_the_opponent_plays() -> None:
    state = hive(("bA1", -1, 0), ("wQ", 0, 0), ("bA2", 1, 0), to_move=Color.WHITE, turn=5)
    assert [move.is_pass for move in state.legal_moves()] == [True]
    state.play("pass")
    assert state.color_to_move is Color.BLACK
    assert state.turn_number == 5
    black = state.legal_moves()
    assert black
    assert all(
        move.is_placement and move.piece is not None and move.piece.kind is Bug.QUEEN
        for move in black
    )


def test_surrounding_the_opponent_queen_wins_and_ends_the_game() -> None:
    state = hive(
        ("bQ", 0, 0),
        ("wA1", 1, 0),
        ("wA2", 1, -1),
        ("wA3", 0, -1),
        ("wS1", -1, 0),
        ("wS2", -1, 1),
        ("wB1", 0, 1),
        ("wQ", 2, 0),
    )
    assert state.result is Result.WHITE_WINS
    assert state.outcome(Color.WHITE) == 1.0
    assert state.outcome(Color.BLACK) == -1.0
    assert state.is_terminal()
    assert state.legal_moves() == []


def test_walling_in_your_own_queen_loses() -> None:
    state = hive(
        ("wQ", 0, 0),
        ("wA1", 1, 0),
        ("wA2", 1, -1),
        ("wA3", 0, -1),
        ("wS1", -1, 0),
        ("wS2", -1, 1),
        ("wB1", 0, 1),
        ("bQ", 2, 0),
    )
    assert state.result is Result.BLACK_WINS


def test_filling_the_last_shared_gap_draws() -> None:
    # Queens are adjacent. Every neighbor except the shared hex (1, -1) is full.
    # The grasshopper jump lands there and surrounds both queens at once.
    state = hive(
        ("wQ", 0, 0),
        ("bQ", 1, 0),
        ("wA1", 0, -1),
        ("wA2", -1, 0),
        ("wA3", -1, 1),
        ("wS1", 0, 1),
        ("bA1", 2, 0),
        ("bA2", 2, -1),
        ("bA3", 1, 1),
        ("bS1", 1, -2),
        ("wG1", 1, -3),
    )
    assert state.result is None
    landing = Hex(1, -1)
    assert landing in moving(state, "wG1")
    jump = next(move for move in state.legal_moves() if move.dest == landing)
    state.apply(jump)
    assert state.result is Result.DRAW
    assert state.outcome(Color.WHITE) == 0.0
    assert state.legal_moves() == []
    state.undo()
    assert state.result is None
    assert state.board.find(parse_piece("wG1")) == Hex(1, -3)


def test_a_beetle_on_the_queen_does_not_count_as_a_neighbor() -> None:
    buried = hive(("bQ", 0, 0), ("wB1", 0, 0), ("wQ", 1, 0))
    assert buried.result is None
    surrounded = hive(
        ("bQ", 0, 0),
        ("wB1", 0, 0),
        ("wA1", 1, 0),
        ("wA2", 1, -1),
        ("wA3", 0, -1),
        ("wS1", -1, 0),
        ("wS2", -1, 1),
        ("wB2", 0, 1),
        ("wQ", 2, 0),
    )
    assert surrounded.result is Result.WHITE_WINS
