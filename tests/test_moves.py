from game.board import Board
from game.hex import Hex
from game.pieces import Ant, Queen


def place_piece(board, piece, hex_pos):
	piece.position = hex_pos
	board.place(hex_pos, piece)


def test_ant_can_reach_non_adjacent_perimeter_hex():
	board = Board()
	ant = Ant("white", Hex(0, 0))
	place_piece(board, ant, Hex(0, 0))

	# Compact hive that stays connected after removing the ant.
	place_piece(board, Queen("white"), Hex(1, 0))
	place_piece(board, Queen("white"), Hex(1, -1))
	place_piece(board, Queen("white"), Hex(0, -1))

	moves = ant.possible_moves(board)

	assert any(ant.position.distance_to(move) > 1 for move in moves)


def test_ant_has_no_moves_when_it_breaks_hive_connectivity():
	board = Board()
	ant = Ant("white", Hex(0, 0))
	place_piece(board, ant, Hex(0, 0))

	# Ant is a bridge between two pieces; moving it would split the hive.
	place_piece(board, Queen("white"), Hex(-1, 0))
	place_piece(board, Queen("white"), Hex(1, 0))

	assert ant.possible_moves(board) == []


def test_ant_can_slide_rejects_tight_gate():
	board = Board()
	ant = Ant("white", Hex(0, 0))
	place_piece(board, ant, Hex(0, 0))

	to_hex = Hex(1, 0)
	shared_neighbors = set(ant.position.get_neighbors()).intersection(to_hex.get_neighbors())

	for n in shared_neighbors:
		place_piece(board, Queen("white"), n)

	# Extra neighbor keeps remaining hive connected after removing the ant.
	place_piece(board, Queen("white"), Hex(2, -1))

	assert ant.can_slide(board, ant.position, to_hex) is False

