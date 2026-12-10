"""Throughput of the same random rollout the search uses."""

from __future__ import annotations

import random
import time

from game.state import GameState

from mcts.eval import HeuristicEvaluator
from mcts.search import MCTS


def playouts_per_second(
    *,
    seconds: float = 1.0,
    warmup_plies: int = 12,
    rollout_depth: int = 24,
    seed: int = 0,
) -> float:
    """Finished rollouts per second from a fixed mid-game position.

    The position is ``warmup_plies`` random moves from the opening, so ants and
    spiders are usually on the board. Each sample is one rollout of
    ``rollout_depth`` and is undone, which is how a simulation spends its time.
    """
    rng = random.Random(seed)
    state = GameState()
    for _ in range(warmup_plies):
        if state.is_terminal():
            break
        state.apply(rng.choice(state.legal_moves()), record=False)
    search = MCTS(
        iterations=1,
        seed=seed,
        rollout_depth=rollout_depth,
        evaluator=HeuristicEvaluator(),
    )
    # One throwaway rollout pays for import and cache warmup.
    search._rollout(state)
    finished = 0
    started = time.perf_counter()
    while time.perf_counter() - started < seconds:
        search._rollout(state)
        finished += 1
    elapsed = time.perf_counter() - started
    if elapsed <= 0:
        return 0.0
    return finished / elapsed


def describe_hardware() -> str:
    """A short CPU line from ``/proc/cpuinfo`` for the README measurements."""
    model = "unknown CPU"
    count = 0
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("model name"):
                    model = line.split(":", 1)[1].strip()
                elif line.startswith("processor"):
                    count += 1
    except OSError:
        return model
    if count:
        return f"{model} ({count} processors), single thread"
    return model
