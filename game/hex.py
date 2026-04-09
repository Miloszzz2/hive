from typing import List, Tuple


class Hex:
    # q and r based

    def __init__(self, q: int, r: int) -> None:
        """Initialize a hexagon with q and r coordinates."""
        self.q: int = q
        self.r: int = r

    @property
    def cube(self) -> Tuple[int, int, int]:
        """Convert to cube coordinates (x, y, z)."""
        return (self.q, -self.q - self.r, self.r)
    
    @staticmethod
    def from_cube(x: int, y: int, z: int) -> "Hex":
        """Create a Hexagon from cube coordinates (x, y, z)."""
        assert x+y+z == 0, "Invalid coordinates"
        return Hex(x, z)

    def __add__(self, other: "Hex") -> "Hex":
        """Add two hexagons together."""
        return Hex(self.q + other.q, self.r + other.r)
    
    def __sub__(self, other: "Hex") -> "Hex":
        """Subtract one hexagon from another."""
        return Hex(self.q - other.q, self.r - other.r)

    def distance_to(self, other: "Hex") -> int:
        """Calculate the distance to another hexagon."""
        x1, y1, z1 = self.cube
        x2, y2, z2 = other.cube
        return int((abs(x1 - x2) + abs(y1 - y2) + abs(z1 - z2)) / 2)

    @staticmethod
    def direction(index: int) -> "Hex":
        """Get a direction hexagon by index (0-5)."""
        directions: List[Hex] = [
            Hex(1, 0), Hex(1, -1), Hex(0, -1), # bottom-right, top-right, top
            Hex(-1, 0), Hex(-1, 1), Hex(0, 1) # top-left, bottom-left ,bottom
        ]
        return directions[index]
    
    def get_neighbors(self) -> List["Hex"]:
        """Get all 6 neighboring hexagons."""
        return [self + Hex.direction(i) for i in range(6)]
    
    def __eq__(self, other: object) -> bool:
        """Check if two hexagons are equal."""
        if not isinstance(other, Hex):
            return False
        return self.q == other.q and self.r == other.r

    def __hash__(self) -> int:
        """Get hash of the hexagon for use in sets and dictionaries."""
        return hash((self.q, self.r))
    
    def __repr__(self) -> str:
        """Return string representation of the hexagon."""
        return f"Hex({self.q}, {self.r})"
