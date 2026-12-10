# Hive

A Python engine for [Hive](https://www.gen42.com/games/hive), started as a portfolio project for data, machine-learning, and Python roles. The board is a connected cluster of hexagonal tiles. Each insect moves differently, and the winner is the player who surrounds the opponent's Queen Bee.

The rules engine (stage 1) and an MCTS bot (stage 2) are in place. A React UI and a self-play network are the later stages.

## Status

| Stage | What | State |
| --- | --- | --- |
| 1 | Rules engine (`game/`) | Done |
| 2 | MCTS bot, greedy and random baselines, terminal play (`mcts/`) | Done |
| 3 | React UI | Not started (`viz/` holds the slot; the text board is in `game`) |
| 4 | AlphaZero-style self-play network | Not started (`neural/`). `Evaluator` is the plug-in point |
| 5 | Full UHP process | A minimal stdin/stdout loop is in `python -m mcts uhp` (`info`, `newgame`, `play`, `validmoves`, `bestmove`, `undo`) |

The base set is implemented: Queen Bee, Beetle, Grasshopper, Spider, and Soldier Ant. Mosquito, Ladybug, and Pillbug are named in the piece enum so they can be added without renaming tiles, and they are rejected if a move string mentions them.

## Rules the engine plays

White starts. Each player has 1 Queen, 2 Beetles, 3 Grasshoppers, 2 Spiders, and 3 Soldier Ants.

- The opening tile is placed at axial `(0, 0)`. The second player's first tile may touch it. After that, a drop must touch a tile whose top is friendly and must not touch a tile whose top belongs to the opponent. A beetle gives its whole stack that beetle's colour.
- The queen may be placed on turn 1 and must be placed by that player's 4th turn. Until she is on the board, that player can only drop tiles.
- Pieces slide under the One Hive rule and the Freedom To Move rule. A ground tile whose hex is the only link in the hive cannot move. A beetle standing on another tile can, because the hex stays occupied. Multi-step moves (ant, spider) keep contact with the hive on every step, with the moving tile lifted first.
- Queen: one slide. Beetle: one step, including up and down stacks; gates use stack height after the beetle is lifted (both gates must be strictly taller than both ends to block). Grasshopper: jump in a straight line over at least one occupied hex, stacks included, and land on the first empty hex. Spider: exactly three slides, no hex repeated. Soldier Ant: any number of slides around the outside.
- A player with no legal drop or move passes. The game ends when a queen's six neighbours are all occupied. Surrounding the opponent's queen wins, including when a player closes their own queen in. Closing both on the same move is a draw. A beetle standing on a queen is not one of those six neighbours.
- Identical tiles in hand are not listed twice. The placement uses the lowest Universal Hive Protocol index still in hand (`wA1` before `wA2`).

### Choices worth knowing

**Queen on turn 1.** The printed rules allow it. [Mzinga](https://github.com/jonthysell/Mzinga/wiki/Perft) and the UHP examples do not: their perft table starts at 4 opening moves, not 5. `GameState()` follows the printed rules. `GameState(allow_queen_first=False)` follows Mzinga, which is what the perft tests check.

**No draw by repetition in the rules.** The engine will pass forever if both players can only pass. Matches and MCTS rollouts stop that: two passes in a row, or the same position three times (after both queens are down, ply is ignored), are draws. A ply cap is scored with the heuristic: a lead of at least 0.12 is a win, otherwise a draw.

**UHP strings are not unique.** `wA1 wS1-` and another reference to the same hex are the same move. The printer picks one neighbour, in a fixed direction order, and prefers a tile that is not the piece being moved. Parsing accepts any legal reference. Climbing onto a stack is `wB1 wQ` with no direction character. The opening move is just `wS1`.

**Coordinates.** Pointy-top axial `(q, r)`, `+q` east, `+r` southeast, matching the UHP edge indicators (`wS1-` east, `wS1/` northeast, `wS1\` southeast, `/wS1` southwest, `-wS1` west, `\wS1` northwest).

**Finished games.** After the move that surrounds a queen, the turn advances and `result` is `WhiteWins`, `BlackWins`, or `Draw`. `legal_moves()` is empty. The UHP game string is the move history from the opening (`Base;InProgress;White[3];wS1;…`). A position built with `GameState.from_stacks` has no history, so it will not emit a game string.

## Layout

```
game/     rules engine (hexes, stacks, move generation, UHP, perft)
mcts/     UCT/PUCT search, heuristic, bots, matches, tiny UHP engine
neural/   stage 4
viz/      stage 3
tests/    pytest
```

`GameState.legal_moves`, `apply` / `undo`, and `position_key` are what the search calls. `apply(..., record=False)` skips UHP formatting. `undo` restores the board, the reserves, and the result. `position_key` translates the hive so the minimum coordinates are zero; rotations stay distinct.

## Playing

```bash
python -m mcts play --human white --iterations 80
python -m mcts match --white mcts --black random --games 4 --iterations 40
python -m mcts evaluate --opponent greedy --games 6 --iterations 80
python -m mcts bench --seconds 2
python -m mcts uhp
```

`MCTSBot` searches with UCT. `algorithm="puct"` uses the priors from the evaluator (uniform unless `HeuristicEvaluator(shaped_priors=True)`). A network later replaces that evaluator and keeps the same search. Rollouts are random, cut off by depth, and scored with the heuristic (queen rings, a stack on a queen, pinned pieces, mobility).

Move generation finds articulation points with one depth-first search instead of a breadth-first search per hex. On the machine below, a 16-ply position with 34 legal moves went from about 1,600 generations per second to about 2,600. Perft depths 0–5 are unchanged.

## Measured strength

Intel Xeon, 4 processors, one thread, Python 3.12. Rollouts are depth 24 from a 12-ply random opening, apply/undo, 2 second sample: **40 rollouts/second**.

Games alternate colors. Each game builds fresh bots (`seed + game index`). MCTS rollout depth was 12 against random and greedy, and 10 in the budget comparison. The score is `(wins + half the draws) / games` for the first bot. The interval is a normal 95% CI from the sample variance of those points. When every game has the same score the variance is 0 and that interval collapses; the Wilson interval on the win rate is quoted beside those rows.

| Match | Games | Ply cap | First bot W-D-L | Endings | Score |
| --- | --- | --- | --- | --- | --- |
| MCTS 40 iterations vs random | 8 | 70 | 8-0-0 | 4 surrounds, 4 heuristic caps | 1.00. Wilson 95% on the win rate [0.68, 1.00] |
| MCTS 80 iterations vs greedy one-ply | 6 | 70 | 0-0-6 | 5 surrounds, 1 heuristic cap | 0.00. Wilson 95% on the MCTS win rate [0.00, 0.39] |
| MCTS 20 iterations vs MCTS 80 | 4 | 50 | 1-3-0 | all four hit the ply cap | 0.625, 95% CI [0.38, 0.87] |

Seeds for those runs were `10 + i` / `500 + i`, `20 + i` / greedy (deterministic), and `30 + i` / `80 + i`. At these budgets the random-rollout search beats a random player and loses to the one-ply heuristic it is trying to estimate. The 20-vs-80 sample is too short, and every game was cut off, so it does not show that the larger budget is stronger.

## Develop

Requires Python 3.11+.

```bash
pip install -e ".[dev]"
ruff check .
ruff format --check .
mypy
python -m pytest
```

`pytest` includes the Mzinga base perft numbers for depths 0 through 5 (1, 4, 96, 1,440, 21,600, 516,240). Depth 5 is the first one that moves pieces. On a single core it finishes in a few seconds. Deeper published depths are not run here.

A short game:

```python
from game import GameState

state = GameState()
state.play("wS1")
state.play("bG1 -wS1")
print(state.render())
print(state.legal_move_strings())
```

Perft from the command line (Mzinga opening rules):

```bash
python -m game.perft
```

## Checking the move generator

Perft counts are taken from [MzingaPerft 0.12.9](https://github.com/jonthysell/Mzinga/wiki/Perft), not estimated. The unit tests cover each insect, gates (including beetle stack heights), one-hive bridges versus a beetle on top, grasshopper gaps and jumps into a ring, the spider's exact three steps, the ant circling a hive, the queen deadline, pass, a win, a self-enclosure loss, and a shared-hex draw.
