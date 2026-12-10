"""Monte Carlo tree search for Hive.

UCT over :class:`game.state.GameState`, with random rollouts and a heuristic
cutoff. The evaluator interface is what a later policy/value network plugs into.
"""

from mcts.bots import GreedyBot, MCTSBot, RandomBot
from mcts.eval import HeuristicEvaluator
from mcts.search import MCTS

__all__ = [
    "MCTS",
    "GreedyBot",
    "HeuristicEvaluator",
    "MCTSBot",
    "RandomBot",
]
