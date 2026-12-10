"""Movement of each base insect, including gates, stacks, and exact spider paths."""

from __future__ import annotations

from game.board import Board
from game.hex import Hex
from game.notation import parse_piece
from game.rules import articulation_hexes, can_slide
from tests.conftest import hive, moving


def test_queen_slides_one_hex_and_stays_in_contact() -> None:
    # Queen west of a single friendly ant. She can step to either side of it
    # and cannot jump to the far side.
    state = hive(("wQ", 0, 0), ("wA1", 1, 0))
    assert moving(state, "wQ") == {Hex(1, -1), Hex(0, 1)}


def test_queen_cannot_slide_through_a_gate() -> None:
    # East of the queen is empty and touches the hive, so the only reason it
    # is illegal is the two occupied gates beside that step.
    src = Hex(0, 0)
    blocked = Hex(1, 0)
    gates = set(src.get_neighbors()) & set(blocked.get_neighbors())
    assert gates == {Hex(1, -1), Hex(0, 1)}
    state = hive(
        ("wQ", 0, 0),
        ("bA1", 1, -1),
        ("bS1", 2, -1),
        ("bS2", 2, 0),
        ("bA2", 2, 1),
        ("bA3", 1, 1),
        ("bQ", 0, 1),
        ("wA1", 0, -1),  # a legal step, so the queen is not merely immobilized
    )
    destinations = moving(state, "wQ")
    assert blocked not in destinations
    assert destinations
    assert all(src.distance_to(dest) == 1 for dest in destinations)


def test_ground_slide_is_blocked_only_when_both_gates_are_occupied() -> None:
    src = Hex(0, 0)
    dst = Hex(1, 0)
    gate_a, gate_b = set(src.get_neighbors()) & set(dst.get_neighbors())
    board = Board()
    board.place(gate_a, parse_piece("wA1"))
    board.place(gate_b, parse_piece("wA2"))
    assert can_slide(board, src, dst) is False
    board.remove(gate_b)
    assert can_slide(board, src, dst) is True
    assert can_slide(board, src, Hex(2, 0)) is False


def test_beetle_gate_compares_stack_heights_after_the_beetle_is_lifted() -> None:
    # FAQ formula: blocked when both gates are strictly taller than both ends.
    # Destination height 1, gates height 2 -> blocked. Gates height 1 -> open,
    # because a gate as tall as the destination is not strictly taller.
    src = Hex(0, 0)
    dst = Hex(1, 0)
    gates = list(set(src.get_neighbors()) & set(dst.get_neighbors()))

    blocked = Board()
    blocked.place(dst, parse_piece("wQ"))
    for gate, bottom, top in zip(gates, ("bA1", "bA2"), ("bB1", "bB2"), strict=True):
        blocked.place(gate, parse_piece(bottom))
        blocked.place(gate, parse_piece(top))
    assert can_slide(blocked, src, dst) is False

    open_gate = Board()
    open_gate.place(dst, parse_piece("wQ"))
    open_gate.place(gates[0], parse_piece("bA1"))
    open_gate.place(gates[1], parse_piece("bA2"))
    assert can_slide(open_gate, src, dst) is True


def test_beetle_climbs_onto_a_neighbor_and_drops_into_a_surrounded_hex() -> None:
    state = hive(("wQ", 0, 0), ("wB1", 1, 0), ("bQ", 0, 1))
    assert Hex(0, 0) in moving(state, "wB1")

    # Beetle sits on wA1. The hex to the east is walled at ground level, which
    # stops a queen, and the beetle can still drop in: after it is lifted the
    # source stack is as tall as the gates, so the gate is not strictly taller.
    beetle = hive(
        ("wA1", 0, 0),
        ("wB1", 0, 0),
        ("wQ", 1, -1),
        ("bQ", 0, 1),
        ("bA1", 1, 1),
        ("bA2", 2, 0),
        ("bA3", 2, -1),
    )
    assert Hex(1, 0) in moving(beetle, "wB1")
    queen_on_ground = hive(
        ("wQ", 0, 0),
        ("bQ", 1, -1),
        ("bA1", 0, 1),
        ("bA2", 1, 1),
        ("bA3", 2, 0),
        ("wA1", 2, -1),
    )
    assert Hex(1, 0) not in moving(queen_on_ground, "wQ")


def test_grasshopper_jumps_a_line_and_stops_at_a_gap() -> None:
    line = hive(
        ("wG1", 0, 0),
        ("wQ", 1, 0),
        ("bA1", 2, 0),
        ("bQ", 0, 1),
    )
    assert Hex(3, 0) in moving(line, "wG1")
    assert Hex(1, 0) not in moving(line, "wG1")
    assert Hex(2, 0) not in moving(line, "wG1")

    # The black queen sits past the gap and is joined to the hive around it,
    # so (2, 0) stays empty and the grasshopper cannot skip over to (4, 0).
    gap = hive(
        ("wG1", 0, 0),
        ("wQ", 1, 0),
        ("bA1", 0, 1),
        ("wA1", 1, 1),
        ("wA2", 2, 1),
        ("wA3", 3, 1),
        ("bQ", 3, 0),
    )
    reached = moving(gap, "wG1")
    assert Hex(2, 0) in reached
    assert Hex(3, 0) not in reached
    assert Hex(4, 0) not in reached


def test_grasshopper_jumps_stacks_and_can_land_inside_a_ring() -> None:
    stacked = hive(
        ("wG1", 0, 0),
        ("wQ", 1, 0),
        ("bB1", 1, 0),
        ("bQ", 0, 1),
    )
    assert Hex(2, 0) in moving(stacked, "wG1")

    # The landing hex is surrounded. A slider could not enter it; a jump can.
    into_ring = hive(
        ("wG1", -1, 0),
        ("wA1", 0, 0),
        ("bQ", 1, -1),
        ("bA1", 2, -1),
        ("bA2", 2, 0),
        ("bA3", 1, 1),
        ("wQ", 0, 1),
    )
    assert Hex(1, 0) in moving(into_ring, "wG1")


def test_spider_walks_exactly_three_steps_and_does_not_backtrack() -> None:
    # One queen to walk around. The ring is six hexes, so three steps either
    # way end on the opposite hex and nowhere else. A neighbor is one step
    # away; reaching it in three steps would require stepping back.
    state = hive(("wS1", 0, 0), ("wQ", 1, 0))
    assert moving(state, "wS1") == {Hex(2, 0)}


def test_ant_reaches_every_hex_around_a_single_queen_except_its_own() -> None:
    state = hive(("wA1", 0, 0), ("wQ", 1, 0))
    queen = Hex(1, 0)
    expected = {hex_pos for hex_pos in queen.get_neighbors() if hex_pos != Hex(0, 0)}
    reached = moving(state, "wA1")
    assert Hex(2, 0) in reached
    assert any(Hex(0, 0).distance_to(dest) > 1 for dest in reached)
    assert reached == expected


def test_ant_cannot_enter_a_hex_whose_only_entrance_is_a_gate() -> None:
    far = Hex(2, 0)
    # Every neighbor of `far` except the ant is occupied, and the step from
    # the ant is exactly the gated crack between bA1 and bA2.
    state = hive(
        ("wQ", 0, 0),
        ("wA1", 1, 0),
        ("wA2", 0, 1),
        ("bA1", 2, -1),
        ("bA2", 1, 1),
        ("bA3", 2, 1),
        ("bQ", 3, 0),
        ("bS1", 3, -1),
    )
    assert far not in state.board.cells
    # Not a One Hive pin: every physical exit, including `far`, is a gate.
    assert Hex(1, 0) not in articulation_hexes(state.board)
    assert moving(state, "wA1") == set()
