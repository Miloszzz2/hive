from game.hex import Hex


class GameState:
    def __init__(self, board):
        """Initialize the game state with a board and set up initial game variables."""
        self.board = board
        self.current_player = "white"
        self.player_hands = {"white": [], "black": []}
        self.turn_count = 0
        self.last_move = None
        self.game_over = False

    def get_legal_moves(self):
        """Returns a list of all legal moves available to the current player."""
        return []

    def apply_move(self, move):
        """Apply a move to the current game state and update board/player state accordingly."""
        pass

    def check_winner(self):
        """
        Checks if the game has ended and returns the winner.
        Returns 'white', 'black', 'draw', or None if game is still ongoing.
        A player wins when their queen is surrounded (all 6 neighbors occupied).
        """
        white_queen_pos: Hex = self.board.white_queen_pos
        black_queen_pos: Hex = self.board.black_queen_pos

        if white_queen_pos.get_neighbors() == 6 and black_queen_pos.get_neighbors() == 6:
            return "draw"
        elif white_queen_pos.get_neighbors() == 6:
            return "white"
        elif black_queen_pos.get_neighbors() == 6:
            return "black"

        return None

    def is_terminal(self):
        """
        Checks if the current game state is terminal (game is over or no legal moves available).
        Returns True if the game has ended, False otherwise.
        """
        if self.check_winner() is not None or len(self.get_legal_moves()) == 0:
            return True
        return False

    def get_reward(self):
        """
        Returns the reward for the current player in the current game state.
        Used for reinforcement learning: 1.0 for win, 0.0 for draw, -1.0 for loss.
        """
        winner = self.check_winner()

        if winner == "draw":
            return 0.
        elif winner == "white" and self.current_player == "white":
            return 1
        elif winner == "black" and self.current_player == "black":
            return 1

        return -1

    def get_hash(self) -> int:
        """
        Generates a hash of the game state that is independent of the absolute position of the hive.
        Uses coordinate normalization to ensure identical board layouts at different positions
        produce the same hash value. Used for memoization and game tree searches.
        """
        occupied_hexes = list(self.board.get_all_non_empty_hexes())
        if not occupied_hexes:
            return hash((self.current_player, tuple()))

        min_q = min(h.q for h in occupied_hexes)
        min_r = min(h.r for h in occupied_hexes)

        state_description = []
        for h in sorted(occupied_hexes, key=lambda x: (x.q, x.r)):
            piece = self.board.get_piece_at(h)
            rel_q = h.q - min_q
            rel_r = h.r - min_r
            state_description.append((rel_q, rel_r, piece.color, piece.name))

        full_state = (
            self.current_player,
            tuple(state_description),
            tuple(sorted((color, tuple(sorted([p.name for p in hand])))
                         for color, hand in self.player_hands.items()))
        )

        return hash(full_state)
