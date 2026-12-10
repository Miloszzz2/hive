"""A small Universal Hive Protocol session.

Supported commands: ``info``, ``newgame``, ``newgame Base``, ``play``, ``pass``,
``validmoves``, ``undo``, ``bestmove depth N``, ``bestmove time HH:MM:SS``.
The engine follows Mzinga's opening (the queen cannot be dropped on turn 1)
so a viewer that speaks UHP can drive it. ``bestmove`` is MCTS: depth ``N``
runs ``16 * N`` iterations, and a time limit is a wall-clock budget.
"""

from __future__ import annotations

from game.notation import NotationError
from game.state import GameState, IllegalMoveError

from mcts.bots import MCTSBot


class Engine:
    """One game and one bot. ``reply`` returns the text a viewer should read."""

    def __init__(self, *, seed: int | None = 0) -> None:
        self.state = GameState(allow_queen_first=False)
        self.seed = seed

    def reply(self, line: str) -> str:
        text = line.strip()
        if not text:
            return "ok\n"
        parts = text.split()
        command = parts[0].lower()
        try:
            body = self._dispatch(command, parts[1:])
        except (NotationError, IllegalMoveError, ValueError) as exc:
            return f"err {exc}\nok\n"
        if body:
            return f"{body}\nok\n"
        return "ok\n"

    def _dispatch(self, command: str, args: list[str]) -> str:
        if command == "info":
            from game import __version__

            return f"id hive {__version__}"
        if command == "newgame":
            if args and args[0] != "Base":
                raise ValueError(f"only Base is implemented, not {args[0]}")
            self.state = GameState(allow_queen_first=False)
            return self.state.game_string()
        if command == "play":
            if not args:
                raise ValueError("play needs a move")
            self.state.play(" ".join(args))
            return self.state.game_string()
        if command == "pass":
            self.state.play("pass")
            return self.state.game_string()
        if command == "validmoves":
            return ";".join(self.state.legal_move_strings())
        if command == "undo":
            steps = 1
            if args:
                steps = int(args[0])
            if steps < 1:
                raise ValueError("undo count must be positive")
            for _ in range(steps):
                self.state.undo()
            return self.state.game_string()
        if command == "bestmove":
            return self._bestmove(args)
        raise ValueError(f"unknown command {command}")

    def _bestmove(self, args: list[str]) -> str:
        if len(args) != 2 or args[0] not in {"depth", "time"}:
            raise ValueError("bestmove depth N  or  bestmove time HH:MM:SS")
        if self.state.is_terminal():
            raise ValueError("the game is over")
        if args[0] == "depth":
            depth = int(args[1])
            if depth < 1:
                raise ValueError("depth must be at least 1")
            bot = MCTSBot(iterations=16 * depth, rollout_depth=min(24, 4 * depth), seed=self.seed)
        else:
            bot = MCTSBot(time_limit=_parse_clock(args[1]), rollout_depth=16, seed=self.seed)
        move = bot.choose(self.state)
        from game.notation import format_move

        return format_move(move, self.state.board)


def _parse_clock(text: str) -> float:
    pieces = text.split(":")
    if len(pieces) != 3:
        raise ValueError("time must look like HH:MM:SS")
    hours, minutes, seconds = (int(part) for part in pieces)
    if hours < 0 or not 0 <= minutes < 60 or not 0 <= seconds < 60:
        raise ValueError("time must look like HH:MM:SS")
    return float(hours * 3600 + minutes * 60 + seconds)
