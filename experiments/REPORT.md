# How far does this MCTS get?

This is the stage 4 measurement. The bot is the fast PUCT search the UI already plays: heuristic priors, a short rollout, and the tree kept from the previous move when the position is still in it. There is no network. The question was how much that search is worth, and where it falls over.

## How the games were played

One run, 14 Dec 2026, on an Intel Xeon with 4 processors, Python 3.12.3. Three worker processes, each search in its own process. Wall clock for all 250 games was 1,303 seconds. The config is `experiments/configs/stage4.json`, seed `20261214`. Colors alternate inside each match, and every match has an even number of games, so each bot has the same number of games as White.

A game ends in one of four ways, and the log says which:

- the rules (a queen's six neighbours are filled; both queens on the same move is a draw)
- three visits to the same position, which is a draw
- two passes in a row, which is a draw (this did not happen)
- the ply cap of 80, scored with the heuristic. A lead under 0.12 is a draw. All six capped games were past that margin, so the cap called a winner every time.

Of the 250 games, 208 ended by the rules (108 white wins, 97 black wins, 3 shared-hex draws), 36 were repetition draws, and 6 hit the cap. White won 113, Black won 98, and 39 were draws. That is a small White edge in this sample, score 0.53.

Time limits are wall-clock. The same config on a faster machine searches more iterations. The log stores the iteration count of every search, so a rerun can switch a bot from seconds to a fixed iteration budget. Seeds fix the dice for a given iteration count. They do not make a 0.5 second search bit-identical on another computer.

Score is `(wins + half the draws) / games` for the first bot in the match. The interval is a 95% percentile bootstrap of that score (2,000 resamples). When every game in the match has the same score, the bootstrap has no width, and the interval is the Wilson interval instead. Elo is a Bradley-Terry fit with greedy fixed at 0 and a normal prior of standard deviation 400 on everyone else, so an undefeated bot does not get an infinite rating. The Elo interval is a bootstrap of that fit. The prior is doing real work when a bot's schedule is short.

10 seconds per move is not in the config. The reference UCT engine is not in it either. Both are easy to add; this run did not have them.

## Time

The default bot: exploration 1.4, rollout depth 4, mixed policy (15% random, otherwise the queen-distance heuristic).

Against the one-ply greedy bot:

| Clock | Games | W-D-L | Score | 95% interval | Mean sims / search |
| --- | --- | --- | --- | --- | --- |
| 0.1s | 12 | 4-4-4 | 0.50 | [0.29, 0.75] | 141 |
| 0.5s | 12 | 11-0-1 | 0.92 | [0.75, 1.00] | 639 |
| 1s | 12 | 11-1-0 | 0.96 | [0.88, 1.00] | 1,410 |
| 5s | 8 | 4-1-3 | 0.56 | [0.25, 0.88] | 7,808 |

![MCTS score against greedy at four clocks](results/figures/budget_vs_greedy.png)

Against a random mover, 0.1s, 0.5s, and 1s each won 8 games out of 8 (Wilson [0.68, 1.00]). Greedy itself beat random 11-1-0 in 12 games, score 0.96, interval [0.88, 1.00]. Random is a floor. It does not separate the clocks.

![MCTS score against random](results/figures/budget_vs_random.png)

Head to head, the score is for the bot with the shorter clock (the first name):

| Match | Games | W-D-L for the shorter clock | Score | 95% interval |
| --- | --- | --- | --- | --- |
| 0.1s vs 0.5s | 10 | 5-1-4 | 0.55 | [0.25, 0.80] |
| 0.5s vs 1s | 10 | 1-1-8 | 0.15 | [0.00, 0.40] |
| 1s vs 5s | 6 | 0-2-4 | 0.17 | [0.00, 0.33] |
| 0.1s vs 1s | 8 | 2-0-6 | 0.25 | [0.00, 0.63] |

![Faster bot's score against a slower bot](results/figures/time_ladder.png)

What this supports: 0.1s, about 140 simulations, is level with greedy in 12 games. 0.5s and 1s both beat greedy. In the direct match the 0.5s bot scored 0.15 against the 1s bot, and that interval stays under 0.40. The 1s bot scored 0.17 against the 5s bot in 6 games, and that interval stays under 0.50. Six games is a thin sample. Against greedy the 5s bot scored 0.56 in 8 games, with an interval from 0.25 to 0.88. That sample includes three losses. The interval still covers a strong score, so it is not evidence that 5s got worse, and it is not evidence of a further gain over 1s either. Against greedy the curve is flat once the bot is already winning most games. The 0.1s bot against the 0.5s bot scored 0.55, and that interval includes an even match. The steps that did separate were 0.5s against 1s, and, on six games, 1s against 5s.

There is no 10s point. A 5s game in this run took about 70 seconds when the opponent was greedy, and about 110 seconds when both sides searched (1s vs 5s). Ten seconds a move would have been a much longer run.

## Exploration

Same 0.5s bot, rollout depth 4, mixed policy. Only the PUCT constant changes. The 1.4 row is the default bot's match against greedy, above.

| Constant | Games | W-D-L | Score | 95% interval |
| --- | --- | --- | --- | --- |
| 0.25 | 10 | 8-2-0 | 0.90 | [0.75, 1.00] |
| 0.7 | 10 | 6-2-2 | 0.70 | [0.45, 0.95] |
| 1.4 | 12 | 11-0-1 | 0.92 | [0.75, 1.00] |
| 2.8 | 10 | 9-1-0 | 0.95 | [0.85, 1.00] |
| 5 | 10 | 6-1-3 | 0.65 | [0.35, 0.90] |

![Score against greedy for five exploration constants](results/figures/exploration.png)

The intervals overlap. 2.8 has the best point estimate, 5 and 0.7 the worst. Two direct matches, 8 games each: 0.25 against the default 1.4 scored 0.44 [0.13, 0.75], and 5 against 1.4 scored 0.31 [0.06, 0.56]. Neither separates the bots cleanly. The default of 1.4 is a reasonable choice. This sample is too small to say it is the best one.

The reference engine's UCT constant (sqrt(2), and a different formula) was not retuned here. These matches are PUCT on the fast state.

## Rollouts

Still 0.5s and exploration 1.4. "Mixed" is the shipped bot: with probability 0.15 the rollout plays a random legal move, otherwise it plays the cheap queen-distance score (toward the enemy queen, off your own, with a small beetle bonus). "Heuristic" always plays that score. "Random" never does. Depth 80 is a cap, not a promise to finish the game; a rollout also stops on a surround, two passes, or a repeated position.

| Rollout | Games | W-D-L | Score | 95% interval | Mean sims / search |
| --- | --- | --- | --- | --- | --- |
| 4 ply, mixed | 12 | 11-0-1 | 0.92 | [0.75, 1.00] | 639 |
| 4 ply, random | 10 | 8-2-0 | 0.90 | [0.75, 1.00] | 704 |
| 4 ply, heuristic | 10 | 10-0-0 | 1.00 | [0.72, 1.00] Wilson | 663 |
| 24 ply, random | 10 | 3-2-5 | 0.40 | [0.15, 0.70] | 106 |
| 24 ply, heuristic | 10 | 4-5-1 | 0.65 | [0.45, 0.85] | 313 |
| 80 ply, random | 8 | 1-2-5 | 0.25 | [0.06, 0.50] | 31 |
| 80 ply, heuristic | 8 | 4-0-4 | 0.50 | [0.13, 0.88] | 341 |

![Rollout length and policy against greedy](results/figures/rollouts.png)

At a fixed clock, a longer rollout means fewer iterations. Random playouts to depth 80 managed about 31 simulations a move and lost to greedy. The heuristic rollout ends sooner (it walks toward a queen and sometimes finishes), so it fits more iterations, and it loses less. It still does not beat the short rollout.

Direct matches: depth-4 random against depth-4 heuristic was 4-0-4, score 0.50 [0.13, 0.88], 8 games. The short mixed bot against the depth-80 heuristic scored 0.81 [0.63, 1.00], 8 games, and did not lose. Depth-4 heuristic against depth-24 heuristic scored 0.63 [0.38, 0.81], 8 games, which still includes an even match. The useful result is the one against greedy: past depth 4, spending the half-second on longer playouts made the bot weaker in this sample.

## Elo

Greedy is fixed at 0. Everyone else's rating is pulled toward 0 by the prior. This is not a balanced round-robin. A bot that only played greedy, and won, gets a high rating from that one matchup. A bot that also played the 1s search has a harder schedule. Read the pairwise tables first. The chart is a summary.

![Elo relative to greedy](results/figures/elo.png)

A few ratings, rounded to the nearest point, with the bootstrap interval:

| Bot | Games | W-D-L | Elo | 95% interval |
| --- | --- | --- | --- | --- |
| random | 36 | 0-1-35 | -506 | [-632, -374] |
| greedy | 152 | 39-24-89 | 0 | anchor |
| mcts-0.1s | 38 | 19-5-14 | +113 | [-20, +256] |
| mcts-0.5s | 64 | 37-9-18 | +193 | [+97, +305] |
| mcts-5s | 14 | 8-3-3 | +273 | [+40, +585] |
| mcts-1s | 44 | 33-4-7 | +322 | [+214, +491] |
| c2.8 | 10 | 9-1-0 | +396 | [+232, +543] |

`c2.8` only played the 10 games against greedy. Its rating is that result, shrunk by the prior. It did not play the 1s bot. `mcts-5s` has 14 games and an interval hundreds of points wide; the head-to-head with 1s is the number to use for that pair, and it is 6 games. The full list is in `experiments/results/summary.json`.

## Where the search falls over

The bot takes a one-move surround immediately, before search. The misses are slower than that.

**It steps out of a ring it was building.** In `ladder-0.1-1:4` the 0.1s bot is White and the 1s bot is Black. Black wins on ply 74. White's queen is on 5 neighbours from ply 32. White's spider leaves Black's ring three times:

- ply 53 `wS1 bS2\` (Black's ring 4 to 3)
- ply 59 `wS1 bS2\` (4 to 3)
- ply 65 `wS1 bS2\` (4 to 3)

Black's beetle hops onto the white queen and back (`bB1 wQ` on plies 60, 66, and 70). The last move is `bB1 -bG3`, and White's ring goes from 5 to 6. About 150 simulations keeps re-scoring the spider step. It does not hold the pieces that were one hex from a win.

The same shape shows up at half a second. `ladder-0.5-1:2`, 0.5s White, 1s Black, Black wins on ply 70. White leaves Black's ring with `wG1 bA2-` (ply 47, 4 to 3), `wA2 /bG2` (ply 57, 5 to 4), `wA1 /bG1` (ply 61), and `wA2 -wB1` (ply 65). Black closes with `bB2 -bA3`.

**A beetle on the enemy queen is a shiny move, and the surround finishes anyway.** `budget-5-greedy:1` is greedy as White and the 5s bot as Black. White wins on ply 23. The closing run is short:

```
19 White wG2 -wS1
20 Black bB1 bS2
21 White wG3 wB2\
22 Black bB1 wQ
23 White wA1 wS1\
```

Black's ring goes 4, 4, 5, 5, 6. `bB1 wQ` puts the beetle on White's queen. By the time Black is to move after ply 21, every legal move loses to White's next move, so the last ply is not a missed win. The search had about 7,800 simulations a move and still arrived there against a one-ply opponent. This is one game in an 8-game match that the 5s bot scored 4-1-3. The draw in that match (`budget-5-greedy:3`, 42 plies) is a real rules draw: both queens ended on 6.

**High rings turn into a loop.** `budget-1-greedy:7` is the 1s bot as Black against greedy, 75 plies, repetition draw. From ply 66 the same two moves repeat: `bG2 /wA1` and `wA2 bS1\`, with both rings stuck at 4. Thirty-six games in the whole run ended this way. The search treats the third visit as a draw, and it still walks into the repeat when neither side can finish the ring.

The full move lists for these games, and a few others, are in `experiments/results/traces.md`. Every game's UHP is in `experiments/results/games.jsonl`.

## What this is worth

On this machine, half a second beat the hand-written one-ply bot 11-0-1 in 12 games. One second beat the half-second bot 8-1-1 in 10 games (the half-second bot's score was 0.15). A tenth of a second was a coin flip against greedy, 4-4-4 in 12. Longer rollouts at the same clock throw away iterations and get worse. The exploration constant, between 0.25 and 5, did not separate cleanly.

That is as far as a rollout of a fixed heuristic goes. The losses are plans that take more than a few plies: keep the ring, don't walk the spider off, don't spend the move climbing onto a queen while the last hole is still open. A policy would put probability on those moves before the search starts, and a value would score a queen on five neighbours as nearly decided. `mcts.eval.Evaluator` is the plug-in. Nothing in `neural/` is trained, and this run did not start one.

## Rerun

```bash
pip install -e ".[experiments]"
python -m experiments run --config experiments/configs/stage4.json --out experiments/results
```

`--fresh` deletes the previous log in that directory. A changed config will not resume onto an old log. `--workers` overrides the 3 in the file. Plots and `traces.md` are rebuilt at the end, or on their own with `python -m experiments plot --out experiments/results`.

To make it bigger, copy the JSON and raise `games`. Add a player with `"seconds": 10` and a few matches if you want the 10s point. To pin the search to this machine's iteration counts, replace `seconds` with `iterations` using the means in `summary.json`. White's seed is `seed + match_ordinal * 10000 + game_index`. Black's is that plus 100000. Match ordinal is the position in the file.
