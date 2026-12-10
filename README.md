# Hive

A Python engine for [Hive](https://www.gen42.com/games/hive), started as a portfolio project for data, machine-learning, and Python roles. The board is a connected cluster of hexagonal tiles. Each insect moves differently, and the winner is the player who surrounds the opponent's Queen Bee.

This repository is at **stage 1**: a complete, tested rules engine for the base game. Search, a user interface, and a neural net are laid out and left for later stages.

## Status

| Stage | What | State |
| --- | --- | --- |
| 1 | Rules engine (this package) | Done |
| 2 | MCTS bot | Not started (`mcts/`) |
| 3 | React UI | Not started (`viz/` holds the slot; the text board is in `game`) |
| 4 | AlphaZero-style self-play network | Not started (`neural/`) |
| 5 | Full Universal Hive Protocol engine (stdin/stdout: `newgame`, `validmoves`, `bestmove`, …) | Move strings already parse and print; the process protocol is later |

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

**No draw by repetition.** The rules as implemented have none. Two players who can only pass will pass forever. A search in stage 2 needs its own cutoff.

**UHP strings are not unique.** `wA1 wS1-` and another reference to the same hex are the same move. The printer picks one neighbour, in a fixed direction order, and prefers a tile that is not the piece being moved. Parsing accepts any legal reference. Climbing onto a stack is `wB1 wQ` with no direction character. The opening move is just `wS1`.

**Coordinates.** Pointy-top axial `(q, r)`, `+q` east, `+r` southeast, matching the UHP edge indicators (`wS1-` east, `wS1/` northeast, `wS1\` southeast, `/wS1` southwest, `-wS1` west, `\wS1` northwest).

**Finished games.** After the move that surrounds a queen, the turn advances and `result` is `WhiteWins`, `BlackWins`, or `Draw`. `legal_moves()` is empty. The UHP game string is the move history from the opening (`Base;InProgress;White[3];wS1;…`). A position built with `GameState.from_stacks` has no history, so it will not emit a game string.

## Layout

```
game/     rules engine (hexes, stacks, move generation, UHP, perft)
mcts/     stage 2
neural/   stage 4
viz/      stage 3
tests/    pytest
```

`GameState.legal_moves`, `apply` / `undo`, and `position_key` are the surface a search wants. `apply` mutates in place and `undo` restores reserves, the queen locations, and the result. `position_key` is stable across processes and translates the hive so the minimum coordinates are zero. Rotations stay distinct.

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
