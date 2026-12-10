import pytest
from game.board import Board
from game.hex import Hex


@pytest.fixture
def board():
    """Create a fresh board for each test."""
    return Board()


@pytest.fixture
def hex_positions():
    """Create a set of hex positions for testing."""
    return {
        "center": Hex(0, 0),
        "right": Hex(1, 0),
        "top_right": Hex(1, -1),
        "top": Hex(0, -1),
        "top_left": Hex(-1, 0),
        "bottom_left": Hex(-1, 1),
        "bottom": Hex(0, 1),
    }


# ===== INITIALIZATION TESTS =====


def test_init_creates_empty_board(board):
    """Test that a new board is initialized with empty cells."""
    assert len(board.cells) == 0
    assert board.cells == {}


# ===== PLACE TESTS =====


def test_place_single_piece_on_empty_cell(board, hex_positions):
    """Test placing a piece on an empty cell."""
    piece = "ant"
    hex_center = hex_positions["center"]
    board.place(hex_center, piece)
    assert hex_center in board.cells
    assert board.cells[hex_center] == [piece]


def test_place_multiple_pieces_on_same_cell(board, hex_positions):
    """Test stacking multiple pieces on the same cell."""
    piece1, piece2, piece3 = "ant", "beetle", "grasshopper"
    hex_center = hex_positions["center"]
    board.place(hex_center, piece1)
    board.place(hex_center, piece2)
    board.place(hex_center, piece3)
    assert board.cells[hex_center] == [piece1, piece2, piece3]
    assert len(board.cells[hex_center]) == 3


def test_place_pieces_on_different_cells(board, hex_positions):
    """Test placing pieces on different cells."""
    piece1, piece2 = "ant", "beetle"
    hex_center = hex_positions["center"]
    hex_right = hex_positions["right"]
    board.place(hex_center, piece1)
    board.place(hex_right, piece2)
    assert len(board.cells) == 2
    assert hex_center in board.cells
    assert hex_right in board.cells


def test_place_same_piece_type_multiple_times(board, hex_positions):
    """Test that the same piece type can be placed multiple times."""
    piece = "ant"
    hex_center = hex_positions["center"]
    board.place(hex_center, piece)
    board.place(hex_center, piece)
    assert board.cells[hex_center] == [piece, piece]


# ===== REMOVE TESTS =====


def test_remove_from_empty_cell(board, hex_positions):
    """Test removing from an empty cell returns None."""
    hex_center = hex_positions["center"]
    result = board.remove(hex_center)
    assert result is None
    assert len(board.cells) == 0


def test_remove_from_nonexistent_cell(board, hex_positions):
    """Test removing from a cell that was never occupied."""
    hex_right = hex_positions["right"]
    result = board.remove(hex_right)
    assert result is None


def test_remove_single_piece(board, hex_positions):
    """Test removing the only piece from a cell."""
    piece = "ant"
    hex_center = hex_positions["center"]
    board.place(hex_center, piece)
    result = board.remove(hex_center)
    assert result == piece
    assert hex_center not in board.cells


def test_remove_top_piece_from_stack(board, hex_positions):
    """Test removing only the top piece from a stack."""
    pieces = ["ant", "beetle", "grasshopper"]
    hex_center = hex_positions["center"]
    for piece in pieces:
        board.place(hex_center, piece)

    removed = board.remove(hex_center)
    assert removed == "grasshopper"
    assert board.cells[hex_center] == ["ant", "beetle"]


def test_remove_multiple_pieces_sequentially(board, hex_positions):
    """Test removing multiple pieces in LIFO order."""
    pieces = ["ant", "beetle", "grasshopper"]
    hex_center = hex_positions["center"]
    for piece in pieces:
        board.place(hex_center, piece)

    removed1 = board.remove(hex_center)
    removed2 = board.remove(hex_center)
    removed3 = board.remove(hex_center)

    assert removed1 == "grasshopper"
    assert removed2 == "beetle"
    assert removed3 == "ant"
    assert hex_center not in board.cells


def test_remove_cleans_up_empty_cells(board, hex_positions):
    """Test that empty cells are removed from the dictionary."""
    hex_center = hex_positions["center"]
    board.place(hex_center, "ant")
    board.remove(hex_center)
    assert hex_center not in board.cells


# ===== GET_PIECE_AT TESTS =====


def test_get_piece_at_empty_cell(board, hex_positions):
    """Test getting piece from an empty cell returns None."""
    hex_center = hex_positions["center"]
    result = board.get_piece_at(hex_center)
    assert result is None


def test_get_piece_at_nonexistent_cell(board, hex_positions):
    """Test getting piece from a cell that was never occupied."""
    hex_right = hex_positions["right"]
    result = board.get_piece_at(hex_right)
    assert result is None


def test_get_piece_at_single_piece(board, hex_positions):
    """Test getting the only piece from a cell."""
    piece = "ant"
    hex_center = hex_positions["center"]
    board.place(hex_center, piece)
    result = board.get_piece_at(hex_center)
    assert result == piece


def test_get_piece_at_returns_top_of_stack(board, hex_positions):
    """Test that get_piece_at returns the top piece, not the bottom."""
    pieces = ["ant", "beetle", "grasshopper"]
    hex_center = hex_positions["center"]
    for piece in pieces:
        board.place(hex_center, piece)

    result = board.get_piece_at(hex_center)
    assert result == "grasshopper"


def test_get_piece_at_does_not_remove_piece(board, hex_positions):
    """Test that get_piece_at does not remove the piece."""
    piece = "ant"
    hex_center = hex_positions["center"]
    board.place(hex_center, piece)
    board.get_piece_at(hex_center)
    assert len(board.cells[hex_center]) == 1
    assert board.get_piece_at(hex_center) == piece


# ===== GET_OCCUPIED_NEIGHBORS TESTS =====


def test_get_occupied_neighbors_empty_board(board, hex_positions):
    """Test getting neighbors from an empty board."""
    hex_center = hex_positions["center"]
    neighbors = board.get_occupied_neighbors(hex_center)
    assert neighbors == []


def test_get_occupied_neighbors_no_occupied_neighbors(board, hex_positions):
    """Test getting neighbors when no neighbors are occupied."""
    hex_center = hex_positions["center"]
    board.place(hex_center, "ant")
    neighbors = board.get_occupied_neighbors(hex_center)
    assert neighbors == []


def test_get_occupied_neighbors_one_occupied(board, hex_positions):
    """Test getting neighbors when one neighbor is occupied."""
    hex_center = hex_positions["center"]
    hex_right = hex_positions["right"]
    board.place(hex_right, "ant")
    neighbors = board.get_occupied_neighbors(hex_center)
    assert hex_right in neighbors
    assert len(neighbors) == 1


def test_get_occupied_neighbors_all_occupied(board, hex_positions):
    """Test getting neighbors when all 6 neighbors are occupied."""
    hex_center = hex_positions["center"]
    neighbor_hexes = [
        hex_positions["right"],
        hex_positions["top_right"],
        hex_positions["top"],
        hex_positions["top_left"],
        hex_positions["bottom_left"],
        hex_positions["bottom"],
    ]
    for i, hex_pos in enumerate(neighbor_hexes):
        board.place(hex_pos, f"piece_{i}")

    neighbors = board.get_occupied_neighbors(hex_center)
    assert len(neighbors) == 6
    for hex_pos in neighbor_hexes:
        assert hex_pos in neighbors


def test_get_occupied_neighbors_some_occupied(board, hex_positions):
    """Test getting neighbors when some neighbors are occupied."""
    hex_center = hex_positions["center"]
    hex_right = hex_positions["right"]
    hex_top = hex_positions["top"]
    hex_bottom_left = hex_positions["bottom_left"]

    board.place(hex_right, "ant")
    board.place(hex_top, "beetle")
    board.place(hex_bottom_left, "grasshopper")

    neighbors = board.get_occupied_neighbors(hex_center)
    assert len(neighbors) == 3
    assert hex_right in neighbors
    assert hex_top in neighbors
    assert hex_bottom_left in neighbors


def test_get_occupied_neighbors_ignores_stacked_pieces(board, hex_positions):
    """Test that stacked pieces on same cell count as one occupied neighbor."""
    hex_center = hex_positions["center"]
    hex_right = hex_positions["right"]
    board.place(hex_right, "ant")
    board.place(hex_right, "beetle")
    board.place(hex_right, "grasshopper")

    neighbors = board.get_occupied_neighbors(hex_center)
    assert len(neighbors) == 1


# ===== GET_EMPTY_NEIGHBORS TESTS =====


def test_get_empty_neighbors_empty_board(board, hex_positions):
    """Test getting empty neighbors from an empty board."""
    hex_center = hex_positions["center"]
    empty = board.get_empty_neighbors(hex_center)
    assert len(empty) == 6


def test_get_empty_neighbors_all_neighbors_occupied(board, hex_positions):
    """Test getting empty neighbors when all neighbors are occupied."""
    hex_center = hex_positions["center"]
    neighbor_hexes = [
        hex_positions["right"],
        hex_positions["top_right"],
        hex_positions["top"],
        hex_positions["top_left"],
        hex_positions["bottom_left"],
        hex_positions["bottom"],
    ]
    for i, hex_pos in enumerate(neighbor_hexes):
        board.place(hex_pos, f"piece_{i}")

    empty = board.get_empty_neighbors(hex_center)
    assert len(empty) == 0


def test_get_empty_neighbors_some_occupied(board, hex_positions):
    """Test getting empty neighbors when some neighbors are occupied."""
    hex_center = hex_positions["center"]
    hex_right = hex_positions["right"]
    hex_top = hex_positions["top"]

    board.place(hex_right, "ant")
    board.place(hex_top, "beetle")

    empty = board.get_empty_neighbors(hex_center)
    assert len(empty) == 4
    assert hex_right not in empty
    assert hex_top not in empty


def test_get_empty_neighbors_returns_correct_hexes(board, hex_positions):
    """Test that get_empty_neighbors returns the correct hex positions."""
    hex_center = hex_positions["center"]
    hex_right = hex_positions["right"]
    board.place(hex_right, "ant")
    empty = board.get_empty_neighbors(hex_center)

    expected_empty = [
        hex_positions["top_right"],
        hex_positions["top"],
        hex_positions["top_left"],
        hex_positions["bottom_left"],
        hex_positions["bottom"],
    ]
    assert len(empty) == 5
    for hex_pos in expected_empty:
        assert hex_pos in empty


# ===== INTEGRATION TESTS =====


def test_place_remove_cycle(board, hex_positions):
    """Test a place-remove cycle."""
    piece = "ant"
    hex_center = hex_positions["center"]
    board.place(hex_center, piece)
    assert board.get_piece_at(hex_center) == piece

    removed = board.remove(hex_center)
    assert removed == piece
    assert board.get_piece_at(hex_center) is None


def test_multiple_pieces_at_different_positions(board, hex_positions):
    """Test complex board state with multiple pieces at different positions."""
    hex_center = hex_positions["center"]
    hex_right = hex_positions["right"]
    hex_top = hex_positions["top"]

    # Set up board
    board.place(hex_center, "ant1")
    board.place(hex_center, "ant2")
    board.place(hex_right, "beetle")
    board.place(hex_top, "grasshopper")

    # Verify state
    assert board.get_piece_at(hex_center) == "ant2"
    assert board.get_piece_at(hex_right) == "beetle"
    assert board.get_piece_at(hex_top) == "grasshopper"

    # Get neighbors
    occupied = board.get_occupied_neighbors(hex_center)
    assert len(occupied) == 2

    empty = board.get_empty_neighbors(hex_center)
    assert len(empty) == 4


def test_remove_from_middle_of_stack_integration(board, hex_positions):
    """Test that removing affects only the top, not middle or bottom pieces."""
    pieces = ["ant", "beetle", "grasshopper", "spider"]
    hex_center = hex_positions["center"]
    for piece in pieces:
        board.place(hex_center, piece)

    # Remove top
    removed = board.remove(hex_center)
    assert removed == "spider"

    # Verify remaining pieces still accessible
    remaining_top = board.get_piece_at(hex_center)
    assert remaining_top == "grasshopper"

    # Continue removing
    board.remove(hex_center)
    assert board.get_piece_at(hex_center) == "beetle"


def test_neighbors_with_pieces_on_center(board, hex_positions):
    """Test neighbor queries work correctly regardless of center piece."""
    hex_center = hex_positions["center"]
    hex_right = hex_positions["right"]

    # Place piece on center
    board.place(hex_center, "queen")

    # Place piece on one neighbor
    board.place(hex_right, "ant")

    # Queries should work the same
    occupied = board.get_occupied_neighbors(hex_center)
    assert len(occupied) == 1

    empty = board.get_empty_neighbors(hex_center)
    assert len(empty) == 5
