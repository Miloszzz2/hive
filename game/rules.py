"""Legal destinations for each insect, plus the structural hive rules.

Movement generators assume the moving piece has already been lifted off the
board, so stack heights and connectivity match the position *during* the step.
Pinning (the One Hive rule) is decided by the caller before the lift: a ground
piece whose hex is an articulation point has no moves. A beetle sitting on
another tile does not unpin the hex, because the tile underneath stays.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable

from game.board import Board
from game.hex import AXIAL_DELTAS, DELTA_INDEX, Hex
from game.pieces import PLACEMENT_ORDER, SUPPLY, Bug, Color, Piece

DestinationFn = Callable[[Board, Hex], list[Hex]]


def can_slide(board: Board, src: Hex, dst: Hex) -> bool:
    """Freedom To Move, including beetle gates above the ground.

    ``src`` and ``dst`` must be adjacent. Heights are read as they are *now*,
    which is after the moving piece has been lifted. The step is illegal when
    both gate hexes (the two hexes adjacent to both ``src`` and ``dst``) are
    strictly taller than both ``src`` and ``dst``.

    This is the clarification published for beetles: with the beetle taken off
    its source, if ``min(height(gate)) > max(height(src), height(dst))`` the
    gate is too narrow. On the ground both heights are 0, so any two occupied
    gates block the step. Grasshoppers do not use this test; they jump.
    """
    delta = (dst.q - src.q, dst.r - src.r)
    index = DELTA_INDEX.get(delta)
    if index is None:
        return False
    neighbors = src.get_neighbors()
    gate_a = neighbors[(index - 1) % 6]
    gate_b = neighbors[(index + 1) % 6]
    height_src = board.height(src)
    height_dst = board.height(dst)
    height_a = board.height(gate_a)
    height_b = board.height(gate_b)
    return not (
        height_a > height_src
        and height_a > height_dst
        and height_b > height_src
        and height_b > height_dst
    )


def touches_hive(board: Board, hex_pos: Hex) -> bool:
    """Whether ``hex_pos`` has an occupied neighbor."""
    cells = board.cells
    return any(neighbor in cells for neighbor in hex_pos.get_neighbors())


def articulation_hexes(board: Board) -> set[Hex]:
    """Occupied hexes whose removal splits the hive.

    A hive of two or fewer hexes has none: removing one leaves a single hex,
    which is still one hive. Pinned *pieces* are the top (and only) piece of
    one of these hexes.

    One depth-first search (Tarjan) finds every articulation point. The previous
    check ran a separate breadth-first search per hex; the results are the same,
    and move generation spends most of its time here.
    """
    cells = board.cells
    count = len(cells)
    if count <= 2:
        return set()
    if not board.is_connected():
        # Already split: removing any hex leaves more than one component.
        return set(cells)

    discovery: dict[Hex, int] = {}
    low: dict[Hex, int] = {}
    parent: dict[Hex, Hex | None] = {}
    cut: set[Hex] = set()
    clock = 0

    def visit(hex_pos: Hex) -> None:
        nonlocal clock
        discovery[hex_pos] = low[hex_pos] = clock
        clock += 1
        children = 0
        for neighbor in hex_pos.get_neighbors():
            if neighbor not in cells:
                continue
            if neighbor not in discovery:
                parent[neighbor] = hex_pos
                children += 1
                visit(neighbor)
                low[hex_pos] = min(low[hex_pos], low[neighbor])
                is_root = parent[hex_pos] is None
                if is_root and children > 1:
                    cut.add(hex_pos)
                if not is_root and low[neighbor] >= discovery[hex_pos]:
                    cut.add(hex_pos)
            elif neighbor != parent[hex_pos]:
                low[hex_pos] = min(low[hex_pos], discovery[neighbor])

    start = next(iter(cells))
    parent[start] = None
    visit(start)
    return cut


def queen_destinations(board: Board, origin: Hex) -> list[Hex]:
    """One slide to an adjacent empty hex that stays in contact with the hive."""
    return _ground_steps(board, origin)


def beetle_destinations(board: Board, origin: Hex) -> list[Hex]:
    """One step, onto a stack, down onto the ground, or across either level.

    Climbing onto an occupied neighbor does not need a separate "touch the
    hive" test: the destination *is* the hive. Dropping into an empty hex
    still requires contact, so a beetle cannot walk off into space. The gate
    test applies to both.
    """
    dests: list[Hex] = []
    cells = board.cells
    for neighbor in origin.get_neighbors():
        if not can_slide(board, origin, neighbor):
            continue
        if neighbor not in cells and not touches_hive(board, neighbor):
            continue
        dests.append(neighbor)
    dests.sort(key=_hex_key)
    return dests


def grasshopper_destinations(board: Board, origin: Hex) -> list[Hex]:
    """Jump in a straight line over one or more occupied hexes.

    The landing hex is the first empty hex in that direction. A gap ends the
    line, so the grasshopper cannot skip empty space. Gates do not apply.
    Stacks count as occupied and can be jumped.
    """
    cells = board.cells
    dests: list[Hex] = []
    origin_q = origin.q
    origin_r = origin.r
    for dq, dr in AXIAL_DELTAS:
        q = origin_q + dq
        r = origin_r + dr
        if Hex(q, r) not in cells:
            continue
        # A base-game hive has at most 22 tiles, so the landing hex is close.
        for _step in range(24):
            q += dq
            r += dr
            landing = Hex(q, r)
            if landing not in cells:
                dests.append(landing)
                break
        else:
            raise RuntimeError("grasshopper jump never reached an empty hex")
    dests.sort(key=_hex_key)
    return dests


def spider_destinations(board: Board, origin: Hex) -> list[Hex]:
    """Exactly three ground slides, without revisiting a hex.

    The starting hex counts as already visited, so the spider cannot step
    back onto it. Ending on a hex that is geometrically closer than three is
    allowed when the path taken was three legal steps (the spider has no
    shorter-path option; it simply must walk three).
    """
    found: set[Hex] = set()

    def walk(current: Hex, steps_left: int, visited: set[Hex]) -> None:
        if steps_left == 0:
            found.add(current)
            return
        for neighbor in current.get_neighbors():
            if neighbor in visited or neighbor in board.cells:
                continue
            if not can_slide(board, current, neighbor):
                continue
            if not touches_hive(board, neighbor):
                continue
            visited.add(neighbor)
            walk(neighbor, steps_left - 1, visited)
            visited.remove(neighbor)

    walk(origin, 3, {origin})
    return sorted(found, key=_hex_key)


def ant_destinations(board: Board, origin: Hex) -> list[Hex]:
    """Any number of ground slides around the outside of the hive.

    The search is a flood fill of empty hexes that can be entered by a legal
    slide and that stay in contact with the hive. The origin is not a
    destination. It also does not need to be a transit hex: every hex the ant
    could reach by passing back through the origin is already reachable from
    the first step on that side.
    """
    cells = board.cells
    seen = {origin}
    found: list[Hex] = []
    queue: deque[Hex] = deque((origin,))
    while queue:
        current = queue.popleft()
        for neighbor in current.get_neighbors():
            if neighbor in seen or neighbor in cells:
                continue
            if not can_slide(board, current, neighbor):
                continue
            if not touches_hive(board, neighbor):
                continue
            seen.add(neighbor)
            found.append(neighbor)
            queue.append(neighbor)
    found.sort(key=_hex_key)
    return found


DESTINATIONS: dict[Bug, DestinationFn] = {
    Bug.QUEEN: queen_destinations,
    Bug.BEETLE: beetle_destinations,
    Bug.GRASSHOPPER: grasshopper_destinations,
    Bug.SPIDER: spider_destinations,
    Bug.ANT: ant_destinations,
}


def destinations(board: Board, kind: Bug, origin: Hex) -> list[Hex]:
    """Destinations for an already-lifted piece of ``kind`` that came from ``origin``."""
    try:
        generate = DESTINATIONS[kind]
    except KeyError as exc:
        raise ValueError(f"no movement rule for {kind.name.lower()}") from exc
    return generate(board, origin)


def placement_hexes(board: Board, color: Color) -> list[Hex]:
    """Empty hexes where ``color`` may drop a tile from hand.

    * Empty board: the opening tile goes at the origin. The hive is free to
      translate and rotate, so one coordinate is enough.
    * A player who has no tile on the board yet (Black's first move, in a
      normal game): any empty hex touching the hive. This is the only time a
      new tile may touch the opponent.
    * Otherwise: the hex must touch a tile whose *top* is friendly and must
      not touch a tile whose top is the opponent. A beetle gives the whole
      stack its colour.
    """
    cells = board.cells
    if not cells:
        return [Hex(0, 0)]

    own_anywhere = False
    friendly: set[Hex] = set()
    enemy: set[Hex] = set()
    for hex_pos, stack in cells.items():
        if not own_anywhere:
            for piece in stack:
                if piece.color is color:
                    own_anywhere = True
                    break
        if stack[-1].color is color:
            friendly.add(hex_pos)
        else:
            enemy.add(hex_pos)

    seen: set[Hex] = set()
    perimeter: list[Hex] = []
    for hex_pos in cells:
        for neighbor in hex_pos.get_neighbors():
            if neighbor in cells or neighbor in seen:
                continue
            seen.add(neighbor)
            perimeter.append(neighbor)

    if not own_anywhere:
        perimeter.sort(key=_hex_key)
        return perimeter

    legal: list[Hex] = []
    for candidate in perimeter:
        touches_friendly = False
        touches_enemy = False
        for neighbor in candidate.get_neighbors():
            if neighbor in friendly:
                touches_friendly = True
            elif neighbor in enemy:
                touches_enemy = True
        if touches_friendly and not touches_enemy:
            legal.append(candidate)
    legal.sort(key=_hex_key)
    return legal


def next_piece(color: Color, kind: Bug, remaining: int) -> Piece:
    """The tile that will be placed next: lowest UHP index still in hand."""
    number = SUPPLY[kind] - remaining + 1
    return Piece(color, kind, number)


def placeable_kinds(
    reserve: dict[Bug, int],
    *,
    queen_placed: bool,
    turn_number: int,
    allow_queen_first: bool,
) -> tuple[Bug, ...]:
    """Insect types this player may drop on this turn, in listing order.

    Until that player's queen is on the board they cannot move, and on their
    4th turn (or later, if the 4th turn had no legal queen drop) they may drop
    only the queen. Mzinga additionally forbids the queen on turn 1; the
    printed rules allow it. Pass the reserve counts for one player.
    """
    if not queen_placed and turn_number >= 4:
        if reserve.get(Bug.QUEEN, 0) > 0:
            return (Bug.QUEEN,)
        return ()

    kinds: list[Bug] = []
    for kind in PLACEMENT_ORDER:
        if reserve.get(kind, 0) <= 0:
            continue
        if kind is Bug.QUEEN and (queen_placed or (turn_number == 1 and not allow_queen_first)):
            continue
        kinds.append(kind)
    return tuple(kinds)


def iter_top_pieces(board: Board, color: Color) -> Iterable[tuple[Hex, Piece]]:
    """Top pieces belonging to ``color``, in stable listing order."""
    tops = [
        (hex_pos, stack[-1]) for hex_pos, stack in board.cells.items() if stack[-1].color is color
    ]
    tops.sort(key=lambda item: (_kind_rank(item[1].kind), item[1].number, item[0].q, item[0].r))
    return tops


def _ground_steps(board: Board, origin: Hex) -> list[Hex]:
    dests: list[Hex] = []
    cells = board.cells
    for neighbor in origin.get_neighbors():
        if neighbor in cells:
            continue
        if not can_slide(board, origin, neighbor):
            continue
        if not touches_hive(board, neighbor):
            continue
        dests.append(neighbor)
    dests.sort(key=_hex_key)
    return dests


def _hex_key(hex_pos: Hex) -> tuple[int, int]:
    return (hex_pos.q, hex_pos.r)


def _kind_rank(kind: Bug) -> int:
    return PLACEMENT_ORDER.index(kind)
