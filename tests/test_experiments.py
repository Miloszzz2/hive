"""The measurement harness. Games here are a few plies, so CI stays quick."""

from __future__ import annotations

import json
import random
from pathlib import Path

import pytest
from experiments.__main__ import publish
from experiments.config import game_seed, load_config
from experiments.elo import bootstrap_ratings, fit_ratings, same_score
from experiments.rows import load_jsonl
from experiments.runner import play_config
from experiments.stats import score_interval
from experiments.summary import build_summary, load_meta
from experiments.trace import PlyNote, abandonments, render_traces, ring_trace
from game.notation import format_move
from game.state import GameState

ROOT = Path(__file__).resolve().parents[1]
STAGE4 = ROOT / "experiments" / "configs" / "stage4.json"


def test_stage4_config_matches_the_design() -> None:
    config = load_config(STAGE4)
    assert config.seed == 20261214
    assert config.max_plies == 80
    assert config.elo_anchor == "greedy"
    assert config.elo_prior_sd == 400
    assert config.workers == 3
    total = sum(match.games for match in config.matches)
    assert 200 <= total <= 320
    assert all(match.games % 2 == 0 for match in config.matches)
    assert "mcts-10s" not in config.players
    assert config.players["mcts-0.1s"].seconds == 0.1
    assert config.players["mcts-0.5s"].seconds == 0.5
    assert config.players["mcts-1s"].seconds == 1.0
    assert config.players["mcts-5s"].seconds == 5.0
    assert config.players["mcts-0.5s"].exploration == 1.4
    assert config.players["mcts-0.5s"].rollout_depth == 4
    assert config.players["mcts-0.5s"].rollout_policy == "mixed"
    assert config.players["roll-d4-random"].rollout_policy == "random"
    assert config.players["roll-d80-heuristic"].rollout_depth == 80
    assert config.players["roll-d80-heuristic"].rollout_policy == "heuristic"
    assert config.players["c0.25"].exploration == 0.25
    assert config.players["c5"].exploration == 5.0
    tags = {tag for match in config.matches for tag in match.tags}
    for required in ("budget", "budget-random", "ladder", "explore", "rollout"):
        assert required in tags
    reference = next(match for match in config.matches if match.id == "budget-0.5-greedy")
    assert {"budget", "explore", "rollout"} <= set(reference.tags)
    assert all(match.a in config.players and match.b in config.players for match in config.matches)


def test_config_rejects_an_mcts_bot_with_no_clock(tmp_path: Path) -> None:
    path = _write_config(tmp_path, player_kind="mcts")
    with pytest.raises(ValueError, match="seconds"):
        load_config(path)


def test_score_interval_uses_wilson_when_every_game_agrees() -> None:
    mean, low, high, method = score_interval([1.0] * 6, seed=1, samples=200)
    assert method == "wilson"
    assert mean == 1.0
    assert high == 1.0
    assert 0.55 < low < 0.95
    again = score_interval([1.0, 0.0, 1.0, 0.0, 1.0, 0.0, 1.0, 0.0], seed=2, samples=400)
    assert again[3] == "bootstrap"
    assert again[0] == 0.5
    assert again[1] < 0.5 < again[2]
    assert score_interval([1.0, 0.0, 1.0, 1.0], seed=3, samples=300) == score_interval(
        [1.0, 0.0, 1.0, 1.0],
        seed=3,
        samples=300,
    )


def test_elo_recovers_a_three_to_one_gap_and_stays_finite_when_undefeated() -> None:
    mixed = [("mcts", "greedy", 1.0)] * 150 + [("mcts", "greedy", 0.0)] * 50
    ratings = fit_ratings(mixed, ["greedy", "mcts"], "greedy", 400)
    assert ratings["greedy"] == 0.0
    assert abs(ratings["mcts"] - 190.8) < 25
    perfect = fit_ratings([("mcts", "greedy", 1.0)] * 12, ["greedy", "mcts"], "greedy", 400)
    assert 250 < perfect["mcts"] < 1200
    assert perfect["mcts"] > ratings["mcts"]
    even = fit_ratings([("mcts", "greedy", 0.5)] * 40, ["greedy", "mcts"], "greedy", 400)
    assert abs(even["mcts"]) < 1
    both = (
        [("a", "greedy", 1.0)] * 20
        + [("b", "greedy", 1.0)] * 10
        + [("b", "greedy", 0.0)] * 10
        + [("a", "b", 1.0)] * 12
        + [("a", "b", 0.0)] * 8
    )
    forward = fit_ratings(both, ["greedy", "a", "b"], "greedy", 400)
    backward = fit_ratings(both, ["b", "a", "greedy"], "greedy", 400)
    assert abs(forward["a"] - backward["a"]) < 1
    assert abs(forward["b"] - backward["b"]) < 1
    assert same_score([1.0] * 8)
    point = fit_ratings([("mcts", "greedy", 1.0)] * 8, ["greedy", "mcts"], "greedy", 400)
    interval = bootstrap_ratings(
        [("mcts", "greedy", 1.0)] * 8,
        ["greedy", "mcts"],
        "greedy",
        400,
        samples=100,
        seed=1,
    )
    low, high = interval["mcts"]
    assert abs(high - low) < 1
    assert abs(low - point["mcts"]) < 1
    assert interval["greedy"] == (0.0, 0.0)


def test_games_are_seeded_color_balanced_and_resumable(tmp_path: Path) -> None:
    path = _write_config(tmp_path, with_mcts=True)
    out_a = tmp_path / "a"
    out_b = tmp_path / "b"
    play_config(load_config(path), out_a, workers=1)
    play_config(load_config(path), out_b, workers=2)
    rows_a = {row.game_id: row for row in load_jsonl(out_a / "games.jsonl")}
    rows_b = {row.game_id: row for row in load_jsonl(out_b / "games.jsonl")}
    assert set(rows_a) == set(rows_b)
    for game_id, row in rows_a.items():
        assert row.moves == rows_b[game_id].moves
        assert row.reason == "cap"
        assert len(row.moves) == row.plies == 3
        state = GameState()
        for text in row.moves:
            state.play(text)
        assert state.ply == 3
    assert rows_a["pair:0"].a_white is True
    assert rows_a["pair:1"].a_white is False
    assert rows_a["pair:0"].seed == game_seed(7, 0, 0)
    mcts_game = rows_a["clock:0"]
    assert mcts_game.iterations_a
    assert sum(mcts_game.iterations_a) > 0
    assert mcts_game.rollout_policy_a == "heuristic"
    assert mcts_game.seconds_a is None
    play_config(load_config(path), out_a, workers=1)
    assert len(load_jsonl(out_a / "games.jsonl")) == 4
    meta = load_meta(out_a / "meta.json")
    summary = build_summary(list(rows_a.values()), meta)
    assert summary.games == 4
    assert summary.cap_games == 4
    assert summary.players[0].anchor or any(player.anchor for player in summary.players)
    anchor = next(player for player in summary.players if player.anchor)
    assert anchor.name == "greedy"
    assert anchor.elo == 0.0
    publish(out_a)
    elo = out_a / "figures" / "elo.png"
    assert elo.stat().st_size > 1000
    assert "Games worth reading" in (out_a / "traces.md").read_text(encoding="utf-8")
    csv_text = (out_a / "games.csv").read_text(encoding="utf-8")
    assert "clock:0" in csv_text
    assert (out_a / "summary.json").exists()


def test_a_different_config_does_not_resume(tmp_path: Path) -> None:
    path = _write_config(tmp_path, with_mcts=False)
    out = tmp_path / "out"
    play_config(load_config(path), out, workers=1)
    edited = path.read_text(encoding="utf-8").replace('"seed": 7', '"seed": 8')
    path.write_text(edited, encoding="utf-8")
    with pytest.raises(ValueError, match="different config"):
        play_config(load_config(path), out, workers=1)


def test_ring_notes_spot_a_piece_walking_off() -> None:
    game = GameState()
    rng_moves: list[str] = []
    rng = random.Random(1)
    for _ in range(4):
        move = rng.choice(game.legal_moves())
        text = format_move(move, game.board)
        rng_moves.append(text)
        game.apply(move, record=False)
    notes = ring_trace(rng_moves)
    assert [note.move for note in notes] == rng_moves
    assert notes[-1].ply == 4
    walked = abandonments(
        [
            PlyNote(1, "wA1 somewhere", "White", 0, 4, None),
            PlyNote(2, "bQ elsewhere", "Black", 1, 4, None),
            PlyNote(3, "wA1 away", "White", 1, 2, None),
        ]
    )
    assert len(walked) == 1
    assert "4 -> 2" in walked[0]
    assert "White" in walked[0]
    text = render_traces([])
    assert "No MCTS losses" in text


def _write_config(tmp_path: Path, *, with_mcts: bool = False, player_kind: str = "random") -> Path:
    players: dict[str, object] = {
        "random": {"kind": "random"},
        "greedy": {"kind": "greedy"},
    }
    matches: list[dict[str, object]] = [
        {"id": "pair", "a": "greedy", "b": "random", "games": 2, "tags": ["baseline"]},
    ]
    if player_kind == "mcts":
        players = {"lonely": {"kind": "mcts"}}
        matches = [{"id": "nope", "a": "lonely", "b": "lonely", "games": 1, "tags": []}]
    if with_mcts:
        players["mcts"] = {
            "kind": "mcts",
            "iterations": 2,
            "rollout_depth": 1,
            "rollout_policy": "heuristic",
            "exploration": 1.0,
        }
        matches.append({"id": "clock", "a": "mcts", "b": "random", "games": 2, "tags": ["budget"]})
    payload = {
        "about": "test",
        "seed": 7,
        "max_plies": 3,
        "workers": 1,
        "bootstrap_samples": 100,
        "elo_prior_sd": 400,
        "elo_anchor": "greedy" if player_kind != "mcts" else "lonely",
        "players": players,
        "matches": matches,
    }
    path = tmp_path / "config.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path
