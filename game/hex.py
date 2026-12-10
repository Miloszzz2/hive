"""Axial hex coordinates for a pointy-top Hive board.

Hive has no fixed board. Pieces sit on hexes addressed by axial ``(q, r)``
coordinates (cube ``x = q``, ``z = r``, ``y = -q - r``). The orientation matches
the Universal Hive Protocol: pieces are pointy-top, ``+q`` points east, and
``+r`` points southeast.

Neighbor index (counter-clockwise from east), which is also the order returned
by :meth:`Hex.get_neighbors`:

=======  =========  ================  =================
index    delta      compass           UHP indicator
=======  =========  ================  =================
0        (1, 0)     east / right      ``-`` after the reference
1        (1, -1)    northeast         ``/`` after the reference
2        (0, -1)    northwest         ``\\`` before the reference
3        (-1, 0)    west / left       ``-`` before the reference
4        (-1, 1)    southwest         ``/`` before the reference
5        (0, 1)     southeast         ``\\`` after the reference
=======  =========  ================  =================
"""

from __future__ import annotations

AXIAL_DELTAS: tuple[tuple[int, int], ...] = (
    (1, 0),
    (1, -1),
    (0, -1),
    (-1, 0),
    (-1, 1),
    (0, 1),
)

DELTA_INDEX: dict[tuple[int, int], int] = {delta: index for index, delta in enumerate(AXIAL_DELTAS)}


class Hex:
    """Immutable axial hex."""

    __slots__ = ("_neighbors", "_q", "_r")

    def __init__(self, q: int, r: int) -> None:
        self._q = q
        self._r = r
        self._neighbors: tuple[Hex, ...] | None = None

    @property
    def q(self) -> int:
        return self._q

    @property
    def r(self) -> int:
        return self._r

    @property
    def cube(self) -> tuple[int, int, int]:
        """Cube coordinates ``(x, y, z)`` with ``x + y + z == 0``."""
        return (self._q, -self._q - self._r, self._r)

    @staticmethod
    def from_cube(x: int, y: int, z: int) -> Hex:
        """Create a hex from cube coordinates."""
        assert x + y + z == 0, "Invalid coordinates"
        return Hex(x, z)

    def __add__(self, other: Hex) -> Hex:
        return Hex(self._q + other._q, self._r + other._r)

    def __sub__(self, other: Hex) -> Hex:
        return Hex(self._q - other._q, self._r - other._r)

    def distance_to(self, other: Hex) -> int:
        """Hex distance (length of the shortest path of adjacent steps)."""
        x1, y1, z1 = self.cube
        x2, y2, z2 = other.cube
        return (abs(x1 - x2) + abs(y1 - y2) + abs(z1 - z2)) // 2

    @staticmethod
    def direction(index: int) -> Hex:
        """Unit hex for neighbor index ``index`` (0-5, counter-clockwise from east)."""
        dq, dr = AXIAL_DELTAS[index]
        return Hex(dq, dr)

    def get_neighbors(self) -> tuple[Hex, ...]:
        """The six adjacent hexes, counter-clockwise from east."""
        cached = self._neighbors
        if cached is None:
            q = self._q
            r = self._r
            cached = tuple(Hex(q + dq, r + dr) for dq, dr in AXIAL_DELTAS)
            self._neighbors = cached
        return cached

    def neighbor(self, index: int) -> Hex:
        """Adjacent hex at neighbor index ``index``."""
        return self.get_neighbors()[index]

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Hex):
            return False
        return self._q == other._q and self._r == other._r

    def __hash__(self) -> int:
        return hash((self._q, self._r))

    def __repr__(self) -> str:
        return f"Hex({self._q}, {self._r})"
