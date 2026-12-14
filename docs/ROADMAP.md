# Roadmap

## Stage 6 — better heuristics for the MCTS bot

**Planned. Not implemented.** Nothing in this file is in the bot yet.

Stage 4 measured the current default (fast PUCT, short rollouts) and is still an open pull request. The write-up is `experiments/REPORT.md` on that branch, not on main. These are the numbers to compare against. They are one sample, not a law:

- Against the greedy one-ply bot, the default scored 0.50 at 0.1s per move, 0.92 at 0.5s, and 0.96 at 1s.
- Sweeping the exploration constant from 0.25 to 5 did not separate from the noise.
- Short rollouts beat long ones at the same clock. Depth 24 scored 0.40 against greedy, depth 80 scored 0.25. They lose because a long rollout leaves time for far fewer simulations.
- Elo with greedy set to 0: random about −506, 0.1s about +113, 0.5s about +193, 1s about +322.
- The losses are slow plans. The search misses a queen surround that takes several moves, for example a spider stepping out of the ring around the enemy queen. The same run had 36 repetition draws out of 250 games, and some games hit the 80-ply cap.

The fast bot already has a cheap version of some of this in `mcts/fastsearch.py`. The cutoff score (`fast_value`) uses the queen ring, a beetle sitting on a queen, pins, and mobility. Rollouts are epsilon-greedy: most plies follow `_logit`, which likes stepping onto the enemy ring and dislikes stepping off it. A rollout that sees the same key three times is scored as a draw. Stage 4 says that mix is not enough. This stage changes those pieces one at a time. It does not add a network. `neural/` stays empty.

### Cutoff evaluation

Keep the rollout short. Depth 4 is the default that won the stage 4 comparison, and the plan is to stay there.

At the cutoff, score the position for the side to move with the features that match the losses:

- Occupied neighbours of each queen. Liberties are six minus that count. The current ring term is linear, so the last empty hex is worth the same as the first. Try a weight that grows as the ring fills, and score both queens. A queen with one liberty left should look close to finished; a queen with three should not.
- Mobility, the legal-move count. It is already in the score. Keep the weight small so it does not drown the ring.
- Pinned pieces, ground tiles that are the only bridge. Already in the score. Keep them. They are not the first knob to turn.

Do not store a high heuristic as a proven win. The existing squash into (−1, 1), with non-terminal scores inside 0.95, stays.

### Rollout policy

`_logit` is the obvious place the spider bug can come from. Leaving the enemy ring is punished, so the rollout and the prior both avoid the move that would let another piece take the last hex.

Try a policy that still prefers ring moves, but does not treat "step off a filled ring" as always bad when the queen is one liberty away and another friendly piece can finish. Two concrete options, tried separately:

- Epsilon-greedy, as now, but a higher epsilon on moves that step off the enemy ring once that queen has few liberties left.
- One ply of the queen-ring score instead of the local logit, so the rollout plays the move that leaves the ring more filled, not the move that sits on it.

One-ply lookahead generates moves twice. If that cuts simulations enough to lose the stage 4 tradeoff (short rollouts won because they bought more simulations), drop it and keep the cheaper policy.

### Selection

Optional, and only after the value and the rollout policy have been measured on their own.

Progressive bias, or a fixed order at the root: try ring-closing moves before quiet ones, so the first simulations spend time on the slow surround. PUCT already mixes a prior into `_select`. Stage 4 found the exploration constant did not matter from 0.25 to 5, so retuning that constant is not the work. If a new prior is added, check one constant near the current default (1.4 on the fast bot) and move on.

### Repetition

Matches already draw when a position repeats (`mcts/keys.py`, three visits). Inside the tree, a repeat is not penalised. Only the rollout counts keys. 36 of 250 games were repetition draws.

Try these separately:

- Detect a repeat on the path from the root (or use the match's three-visit rule) and back up a draw, or a small penalty for the player who repeated.
- When two moves have close visit counts, prefer the one that does not repeat, so the bot steps out of a shuffle.

A hard draw in the tree can push the bot into a different bad line. Count repetition draws and real losses separately. A change that trades draws for losses is not a win. There is no target for how negative the penalty should be; pick one, measure, and keep it only if the sample supports it.

### How to measure

The stage 4 harness is not on main. After that pull request merges, rerun it:

```bash
python -m experiments run --config experiments/configs/stage4.json --out experiments/results
```

Copy the JSON and raise `games` for a bigger sample. If the module name moves, keep the same rules: fixed time per move, colors alternate, one seed for the pair, and log the ending as a surround, a repetition draw, or a ply cap.

For each change, A/B it against the untouched default at the same clocks stage 4 used (0.1s, 0.5s, 1s). One change per run. Score is (wins + half the draws) / games, with a confidence interval. Also report Elo with greedy at 0, the way stage 4 did. Use enough games that the interval is narrow enough to tell "same as the default" from "actually better". The point estimates above are the comparison. Do not quote them as the result of the new bot.

Write down simulations per move next to the score. Stage 4's long rollouts lost because they searched less. If a smarter rollout or a heavier heuristic drops the iteration count and the score, it is too expensive. Revert it.

Hold out a fresh sample for the final call. Do not declare success on the games that were used to pick the change.

### Success

All of these, on that fresh sample:

- Against greedy at 0.5s and at 1s, the new interval is not clearly worse than the stage 4 scores (0.92 and 0.96). Overlap means no measured gain. That is acceptable for a change kept because the game logs got cleaner. An interval that sits clearly below those scores means revert. 0.96 is already close to a ceiling, so a cutoff tweak may not move the greedy score at 1s. That is not by itself a failure.
- In a 250-game sample, repetition draws come in under 36, or the interval on that rate sits below the old 36/250 rate. A smaller sample cannot use the count 36 directly.
- The logged losses include fewer of the slow surrounds stage 4 called out (a spider leaving the ring around the enemy queen while the surround was available). This one is a read of the games, not a single number. If the logs look the same, the change did not fix the failure mode, even if the score is flat.
- Depth-4 rollouts stay the default. A config that only wins with depth 24 or 80 fails the stage 4 result (0.40 and 0.25 against greedy).
- The exploration constant is left alone unless a plot shows it suddenly matters. The 0.25–5 sweep was noise.

Anything that needs a network is out of this stage.
