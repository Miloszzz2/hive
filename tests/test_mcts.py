"""MCTS correctness on small, forced positions. Budgets stay tiny for CI."""

from __future__ import annotations

import random
from typing import cast

import pytest
from game.fast import FastState
from game.hex import Hex
from game.moves import PASS, Move
from game.pieces import Color
from game.state import GameState, Result
from mcts.__main__ import main
from mcts.bots import GreedyBot, MCTSBot, RandomBot
from mcts.eval import HeuristicEvaluator, static_value
from mcts.fastsearch import FastMCTS, RolloutPolicy, _best_logit, choose_rollout_move
from mcts.keys import repetition_key
from mcts.match import play_game
from mcts.search import MCTS
from tests.conftest import hive


class _AlwaysPass:
    def choose(self, state: GameState) -> Move:
        del state
        return PASS


def test_mcts_takes_a_one_move_win() -> None:
    state = hive(
        ("bQ", 0, 0),
        ("wA1", 1, 0),
        ("wA2", 1, -1),
        ("wA3", 0, -1),
        ("wS1", -1, 0),
        ("wS2", -1, 1),
        ("wB1", -1, 2),
        ("bA1", 0, 2),
        ("wG1", 0, 3),
        ("wQ", 2, 0),
    )
    before = state.position_key()
    bot = MCTSBot(iterations=1, rollout_depth=2, seed=1)
    move = bot.choose(state)
    assert move.dest == Hex(0, 1)
    assert move.piece is not None and str(move.piece) == "wG1"
    assert state.position_key() == before
    state.apply(move, record=False)
    assert state.result is Result.WHITE_WINS


def test_greedy_and_mcts_avoid_an_immediate_self_surround() -> None:
    # (1, 0) is the last empty hex beside the white queen. Dropping there loses.
    # (3, 0) touches the white ant on (2, -1) and does not touch the queen.
    state = hive(
        ("wQ", 0, 0),
        ("wA1", 1, -1),
        ("wA2", 0, -1),
        ("wA3", -1, 0),
        ("wS1", -1, 1),
        ("wS2", 0, 1),
        ("wB1", 2, -1),
        ("bA1", -2, 0),
        ("bQ", -3, 0),
    )
    losing = [move for move in state.legal_moves() if move.is_placement and move.dest == Hex(1, 0)]
    assert losing, "the self-surround drop should be legal"
    safe = [
        move for move in state.legal_moves() if not (move.is_placement and move.dest == Hex(1, 0))
    ]
    assert safe
    for bot in (
        GreedyBot(),
        MCTSBot(iterations=40, rollout_depth=2, seed=2),
    ):
        choice = bot.choose(state)
        assert choice.dest != Hex(1, 0)
        state_copy = state.copy()
        state_copy.apply(choice, record=False)
        assert state_copy.outcome(Color.WHITE) != -1.0


def test_same_seed_replays_the_same_search() -> None:
    state = GameState(allow_queen_first=False)
    state.play("wS1")
    state.play("bS1 -wS1")
    first = MCTS(iterations=12, rollout_depth=6, seed=7)
    second = MCTS(iterations=12, rollout_depth=6, seed=7)
    a = first.search(state)
    b = second.search(state)
    assert a.move == b.move
    assert a.child_visits == b.child_visits
    assert a.iterations == 12
    assert state.ply == 2


def test_time_budget_stops_early() -> None:
    state = GameState()
    result = MCTS(iterations=100_000, time_limit=0.05, rollout_depth=4, seed=1).search(state)
    assert 1 <= result.iterations < 100_000
    assert result.move in state.legal_moves()


def test_puct_also_finds_the_one_move_win() -> None:
    state = hive(
        ("bQ", 0, 0),
        ("wA1", 1, 0),
        ("wA2", 1, -1),
        ("wA3", 0, -1),
        ("wS1", -1, 0),
        ("wS2", -1, 1),
        ("wB1", -1, 2),
        ("bA1", 0, 2),
        ("wG1", 0, 3),
        ("wQ", 2, 0),
    )
    move = MCTSBot(iterations=8, rollout_depth=2, seed=3, algorithm="puct").choose(state)
    assert move.dest == Hex(0, 1)


def test_heuristic_prefers_a_more_surrounded_enemy_queen() -> None:
    exposed = hive(("wQ", 0, 0), ("bQ", 2, 0), ("wA1", 1, 0))
    crowded = hive(
        ("wQ", 0, 0),
        ("bQ", 2, 0),
        ("wA1", 1, 0),
        ("wA2", 3, -1),
        ("wA3", 3, 0),
        ("wS1", 2, 1),
        ("bA1", 1, -1),
    )
    assert static_value(crowded) > static_value(exposed)


def test_repetition_key_drops_ply_once_both_queens_are_down() -> None:
    early = hive(("wQ", 0, 0), ("bQ", 1, 0), turn=5)
    late = hive(("wQ", 0, 0), ("bQ", 1, 0), turn=9)
    assert early.position_key() != late.position_key()
    assert repetition_key(early) == repetition_key(late)


def test_two_passes_end_the_game_as_a_draw() -> None:
    record = play_game(_AlwaysPass(), _AlwaysPass(), max_plies=10)
    assert record.result is Result.DRAW
    assert record.reason == "passes"
    assert record.plies == 2


def test_random_bot_is_legal_and_seeded() -> None:
    state = GameState()
    bot = RandomBot(seed=4)
    other = RandomBot(seed=4)
    assert bot.choose(state) == other.choose(state)
    assert bot.choose(state) in state.legal_moves()


def test_recorded_passes_are_the_move_list() -> None:
    record = play_game(_AlwaysPass(), _AlwaysPass(), max_plies=4, record_moves=True)
    assert record.moves == ("pass", "pass")
    assert record.reason == "passes"


def test_ply_cap_is_named_and_the_moves_replay() -> None:
    record = play_game(RandomBot(1), RandomBot(2), max_plies=3, record_moves=True)
    assert record.reason == "cap"
    assert record.result in {Result.WHITE_WINS, Result.BLACK_WINS, Result.DRAW}
    assert len(record.moves) == 3
    state = GameState()
    for text in record.moves:
        state.play(text)
    assert state.ply == 3
    assert not state.is_terminal()


def test_rollout_policies_follow_the_dice() -> None:
    game = GameState()
    rng = random.Random(0)
    for _ in range(6):
        if game.is_terminal():
            break
        game.apply(rng.choice(game.legal_moves()), record=False)
    state = FastState.from_game(game)
    moves = state.legal_moves()
    assert len(moves) >= 2
    assert choose_rollout_move(state, moves, random.Random(1), "heuristic", 0.3) == _best_logit(
        state, moves
    )
    assert choose_rollout_move(state, moves, random.Random(4), "random", 0.3) == random.Random(
        4
    ).choice(moves)
    assert choose_rollout_move(state, moves, random.Random(4), "mixed", 0.0) == _best_logit(
        state, moves
    )
    probe = random.Random(4)
    assert probe.random() < 1.0
    assert choose_rollout_move(state, moves, random.Random(4), "mixed", 1.0) == probe.choice(moves)


def test_fast_search_rejects_a_bad_rollout_policy() -> None:
    bad = cast(RolloutPolicy, "sideways")
    with pytest.raises(ValueError, match="rollout_policy"):
        FastMCTS(iterations=1, rollout_policy=bad)
    with pytest.raises(ValueError, match="rollout_depth"):
        FastMCTS(iterations=1, rollout_depth=-1)


def test_heuristic_rollouts_can_search() -> None:
    result = FastMCTS(
        iterations=3,
        rollout_depth=1,
        rollout_policy="heuristic",
        seed=0,
    ).search(FastState())
    assert result.iterations == 3
    assert result.visits >= 1


def test_bench_uses_the_seconds_and_depth_flags(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["bench", "--seconds", "0.05", "--depth", "1"]) == 0
    out = capsys.readouterr().out
    assert "depth 1" in out
    assert "0.05s sample" in out
    assert "rollouts/second" in out
    assert "perft" not in out


def test_bench_rejects_a_non_positive_clock() -> None:
    assert main(["bench", "--seconds", "0", "--depth", "1"]) == 2


def test_priors_sum_to_one() -> None:
    state = GameState()
    moves = state.legal_moves()
    evaluation = HeuristicEvaluator(shaped_priors=True).evaluate(state, moves)
    assert len(evaluation.priors) == len(moves)
    assert abs(sum(evaluation.priors) - 1.0) < 1e-9
    assert state.ply == 0
