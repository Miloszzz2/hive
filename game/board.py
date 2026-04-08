from hex import Hex
class Board:
    def __init__(self):
        # Dictionary: Hex -> list of pieces (stack)
        self.cells = {} 

    def place(self, hex_pos, piece):
        """Places a piece on top of the stack at the given position."""
        if hex_pos not in self.cells:
            self.cells[hex_pos] = []
        self.cells[hex_pos].append(piece)

    def remove(self, hex_pos):
        """Removes only the top piece from the stack."""
        if hex_pos in self.cells:
            piece = self.cells[hex_pos].pop()
            if not self.cells[hex_pos]:
                del self.cells[hex_pos]
            return piece
        return None

    def get_piece_at(self, hex_pos):
        """Returns the visible piece on top (important for game rules)."""
        stack = self.cells.get(hex_pos)
        return stack[-1] if stack else None

    def get_occupied_neighbors(self, hex_pos):
        """Returns a list of Hex objects with pieces around the given position."""
        return [n for n in hex_pos.get_neighbors() if n in self.cells]

    def get_empty_neighbors(self, hex_pos):
        """Returns a list of empty positions around the given position (key for movement)."""
        return [n for n in hex_pos.get_neighbors() if n not in self.cells]
    
    def simple_render(self):
        qs = [h.q for h in self.cells.keys()]
        rs = [h.r for h in self.cells.keys()]
        
        for r in range(min(rs), max(rs) + 1):
            # Wcięcie dla co drugiego rzędu (symulacja heksów)
            row_str = "  " * (r % 2) 
            for q in range(min(qs), max(qs) + 1):
                h = Hex(q, r)
                p = self.get_piece_at(h)
                char = p[0] if p else "."
                row_str += f"({char:^3}) " # ( Q ) lub ( . )
            print(row_str)
