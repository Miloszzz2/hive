# Hive

A Python engine for [Hive](https://www.gen42.com/games/hive), started as a portfolio project for data, machine-learning, and Python roles. The board is a connected cluster of hexagonal tiles. Each insect moves differently, and the winner is the player who surrounds the opponent's Queen Bee.

The rules engine (stage 1), an MCTS bot (stage 2), and a browser UI (stage 3) are in place. Stage 5 packs that UI into one container for Hugging Face Spaces. Stage 6, stronger heuristics for the bot, is planned in [docs/ROADMAP.md](docs/ROADMAP.md) and is not implemented. `neural/` is still an empty slot for a network.

## Status

| Stage | What | State |
| --- | --- | --- |
| 1 | Rules engine (`game/`) | Done |
| 2 | MCTS bot, greedy and random baselines, terminal play (`mcts/`) | Done |
| 3 | React UI (`web/`) and FastAPI (`server/`) | Done |
| 4 | Measure the current MCTS bot | Open pull request, not in this branch. The numbers stage 6 uses are in the roadmap |
| 5 | One container on Hugging Face Spaces | Done. See [Deploy](#deploy) |
| 6 | Heuristic improvements to the bot | Planned, not implemented. [docs/ROADMAP.md](docs/ROADMAP.md) |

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
server/   FastAPI table: new game, legal moves, play, bot, undo, UHP, /healthz
web/      React board (Vite). The page asks the API which moves are legal
neural/   unused slot for a network
viz/      unused slot; the playable UI is web/
tests/    pytest, including the HTTP API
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

The UHP loop accepts `info`, `newgame`, `play`, `validmoves`, `bestmove`, and `undo`.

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

## Faster search

`game/fast.py` is a second implementation of the same rules. Hexes and pieces are integers, so move generation does not allocate a `Hex` per neighbor. The reference `GameState` is unchanged and is the oracle: random games compare legal-move sets, and perft depths 0–5 on the fast state match Mzinga's published base numbers. The bot uses the fast state with PUCT, a softmax prior from a cheap tactical score (toward the enemy queen, off your own), epsilon-greedy rollouts of depth 4, and reuse of the previous tree when the position is still in it.

`python -m mcts.benchmark` prints reference versus fast on one process. One run on the Intel Xeon above (4 processors, Python 3.12):

| Measure | Reference | Fast | Speedup |
| --- | --- | --- | --- |
| Legal moves / s (ply 16, seed 0) | 2,423 | 8,390 | 3.5x |
| Perft 4, nodes / s | 84,200 | 298,000 | 3.5x |
| Random rollouts / s, depth 24 | 49 | 175 | 3.6x |
| MCTS iterations / s | 113 (UCT, rollout 8) | 540 (PUCT, rollout 4) | 4.8x |

The iteration row is the search each bot actually runs, so part of that gap is the shorter rollout. The first three rows are the same work.

### Strength after the change

Same machine. Colors alternate. A new seed each game. The fast bot's clock is the move budget. Score is `(wins + half the draws) / games` for the first bot, with a normal 95% CI. The interval can sit slightly outside `[0, 1]` because it is a normal approximation.

| Match | Games | Ply cap | First bot W-D-L | Endings | Score |
| --- | --- | --- | --- | --- | --- |
| MCTS 1.0 s/move vs greedy one-ply | 8 | 80 | 7-1-0 | all 8 by the rules (1 draw) | 0.938, 95% CI [0.815, 1.060] |
| MCTS 0.5 s/move vs random | 8 | 60 | 8-0-0 | 7 surrounds, 1 cap | 1.00. Wilson 95% on the win rate [0.68, 1.00] |
| MCTS 0.25 s/move vs MCTS 1.0 s/move | 4 | 40 | 1-0-3 | 3 surrounds, 1 cap | 0.250, 95% CI [-0.240, 0.740] |

At one second per move the search beat the greedy bot in this sample (7 wins, 1 rules draw, no losses). The 0.25 s bot lost more often than it won against the 1.0 s bot; four games is a wide interval, and it still includes a toss-up. Seeds were `10 + i` against greedy, `40 + i` / `400 + i` against random, and `70 + i` / `170 + i` for the budget pair.

## Play in the browser

There was no earlier desktop app in this repo (`viz/` is only a note that the UI would be React). The board, hands, and rules all come from the Python engine over HTTP. The page only draws what the API says is legal.

```bash
pip install -e ".[dev]"
make dev          # API on :8000 and Vite on :5173
# or one process, after a frontend build:
make ui           # http://127.0.0.1:8000
```

New game can be you vs the bot, two people on one screen, or bot vs bot. Pick a tile, then a highlighted hex. Undo, UHP import/export, and the bot's think time are in the page. The slider stops at 1 second, which is the default server cap.

The page calls `/api/...` on the same origin. In dev, Vite proxies that to port 8000. The container serves the built page and the API together. Set `VITE_API_BASE` only if the API is on another host.

![Four moves loaded from a UHP game string](web/screenshot.png)

Games live in the memory of that one process. Idle ones are dropped after an hour (`HIVE_GAME_TTL_SECONDS`), and the process keeps at most 64 (`HIVE_MAX_GAMES`). The bot thinks on a small thread pool, at most two searches at once (`HIVE_BOT_WORKERS`). A requested clock is clamped into 0.05–1 second (`HIVE_MIN_THINK_SECONDS`, `HIVE_MAX_THINK_SECONDS`). A value outside 0.01–30 seconds is rejected instead of clamped. `/healthz` returns `{"status": "ok"}`. Undo against the bot also takes back the bot's reply. The move list is a record; stepping back is Undo, one ply at a time (two when the bot just played).

## Deploy

Live app: _not deployed yet._

Checked against the Hugging Face docs on 14 December 2026. Recheck before you rely on this; the free tier has changed before.

- [Spaces Overview](https://huggingface.co/docs/hub/spaces-overview): the default hardware is 2 vCPU, 16 GB RAM, and 50 GB of disk that is not persistent. CPU Basic has no hourly price. Creating a Space that runs on compute (Gradio or Docker) requires a paid plan: PRO for a personal account, Team or Enterprise for an organization. Static Spaces are free. A free personal account in good standing can still host up to 2 Gradio Spaces on ZeroGPU. This project uses Docker, so the paid plan applies even though the CPU Basic hardware itself is not billed by the hour.
- [Using GPU Spaces](https://huggingface.co/docs/hub/spaces-gpus) (sleep time): on `cpu-basic`, the Space goes to sleep after 48 hours without a visit, and the next visitor starts it again. You cannot set a custom sleep time on that hardware. A Space you pause yourself from Settings stays off until someone with write access restarts it. That is separate from the 48-hour sleep.

### One-time setup

1. Create a Hugging Face account. A Docker Space needs a paid plan (PRO on a personal account) before Hugging Face will create it. CPU Basic is still the hardware to pick: 2 vCPU, 16 GB RAM, no hourly charge.
2. Create a Space. SDK: Docker. Hardware: CPU Basic. Public, if this is the portfolio piece. The name you pick is the second half of `HF_SPACE`.
3. Create a write token: Hugging Face → Settings → Access Tokens → New token, role Write.
4. In the GitHub repository settings for this repo:
   - Secret `HF_TOKEN`: the write token.
   - Variable `HF_SPACE`: `your-username/space-name` (Repository → Settings → Secrets and variables → Actions → Variables).
5. Merge to `main`. `.github/workflows/deploy-space.yml` clones the Space and pushes this tree, with `deploy/space-readme.md` copied over the Space `README.md` (YAML front matter, `sdk: docker`, `app_port: 7860`). The project README is not replaced here. If `HF_TOKEN` or `HF_SPACE` is missing, the job prints a line and succeeds. A bad token fails the job, which is what you want once the secret is set.
6. When the Space is up, replace the "not deployed yet" line above with its URL (`https://huggingface.co/spaces/<owner>/<name>`). The first visit after a sleep waits for the container to start.

### Run the container locally

```bash
docker build -t hive .
docker run --rm -p 7860:7860 hive
```

Open http://127.0.0.1:7860. `PORT` changes the port inside the container (7860 is the Spaces default):

```bash
docker run --rm -p 8000:8000 -e PORT=8000 hive
```

Optional limits, same names the process reads:

```bash
docker run --rm -p 7860:7860 \
  -e HIVE_MAX_THINK_SECONDS=1 \
  -e HIVE_MAX_GAMES=64 \
  -e HIVE_GAME_TTL_SECONDS=3600 \
  -e HIVE_BOT_WORKERS=2 \
  hive
```

`make dev` is unchanged: the API on port 8000 and Vite on port 5173. `make ui` builds the page and serves it from the API process without Docker.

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
