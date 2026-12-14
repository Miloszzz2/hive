"""Plots of the summary. One PNG per question, drawn from the match tags."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.axes import Axes

from experiments.summary import MatchSummary, Summary

_BLUE = "#1f4e79"
_GRAY = "#6b6b6b"
_LINE = "#b0b0b0"


def render(summary: Summary, dest: Path) -> list[Path]:
    """Write the PNGs that exist for this summary. Returns the paths."""
    dest.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    budget = _vs(summary, "budget", opponent_kind="greedy")
    if budget:
        written.append(_score_vs_seconds(budget, dest / "budget_vs_greedy.png", "against greedy"))
    random_games = _vs(summary, "budget-random", opponent_kind="random")
    if random_games:
        written.append(
            _score_vs_seconds(random_games, dest / "budget_vs_random.png", "against random")
        )
    ladder = _tagged(summary, "ladder")
    if ladder:
        written.append(_ladder(ladder, dest / "time_ladder.png"))
    explore = [
        match
        for match in _tagged(summary, "explore")
        if match.kind_b == "greedy" and match.exploration_a is not None
    ]
    if explore:
        written.append(_exploration(explore, dest / "exploration.png"))
    rollouts = _tagged(summary, "rollout")
    rollouts = [
        match
        for match in rollouts
        if match.kind_b == "greedy" and match.rollout_depth_a is not None
    ]
    if rollouts:
        written.append(_rollouts(rollouts, dest / "rollouts.png"))
    if summary.players:
        written.append(_elo(summary, dest / "elo.png"))
    return written


def _vs(summary: Summary, tag: str, *, opponent_kind: str) -> list[MatchSummary]:
    matches = [
        match
        for match in _tagged(summary, tag)
        if match.kind_b == opponent_kind and match.seconds_a is not None
    ]
    return sorted(matches, key=lambda match: match.seconds_a or 0.0)


def _tagged(summary: Summary, tag: str) -> list[MatchSummary]:
    return [match for match in summary.matches if tag in match.tags]


def _score_vs_seconds(matches: list[MatchSummary], path: Path, opponent: str) -> Path:
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    xs = [match.seconds_a or 0.0 for match in matches]
    ys = [match.score_a for match in matches]
    lower = [match.score_a - match.ci_low for match in matches]
    upper = [match.ci_high - match.score_a for match in matches]
    ax.errorbar(
        xs,
        ys,
        yerr=[lower, upper],
        fmt="o",
        color=_BLUE,
        ecolor=_BLUE,
        capsize=4,
        markersize=7,
    )
    for match in matches:
        sims = _sims(match.mean_search_iterations_a)
        ax.annotate(
            f"n={match.games}\n{sims}",
            (match.seconds_a or 0.0, match.score_a),
            textcoords="offset points",
            xytext=(8, 6),
            fontsize=8,
            color=_GRAY,
        )
    _score_axis(ax, f"MCTS score {opponent}", "seconds per move")
    ax.set_xscale("log")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return path


def _ladder(matches: list[MatchSummary], path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    labels = [f"{match.player_a}\nvs {match.player_b}" for match in matches]
    ys = [match.score_a for match in matches]
    lower = [match.score_a - match.ci_low for match in matches]
    upper = [match.ci_high - match.score_a for match in matches]
    ax.errorbar(
        range(len(matches)),
        ys,
        yerr=[lower, upper],
        fmt="o",
        color=_BLUE,
        capsize=4,
        markersize=7,
    )
    for index, match in enumerate(matches):
        ax.annotate(
            f"n={match.games}",
            (index, match.score_a),
            textcoords="offset points",
            xytext=(0, 8),
            ha="center",
            fontsize=8,
            color=_GRAY,
        )
    ax.set_xticks(range(len(matches)), labels)
    _score_axis(ax, "Score for the first name", "match")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return path


def _exploration(matches: list[MatchSummary], path: Path) -> Path:
    ordered = sorted(matches, key=lambda match: match.exploration_a or 0.0)
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    xs = [match.exploration_a or 0.0 for match in ordered]
    ys = [match.score_a for match in ordered]
    lower = [match.score_a - match.ci_low for match in ordered]
    upper = [match.ci_high - match.score_a for match in ordered]
    ax.errorbar(xs, ys, yerr=[lower, upper], fmt="o", color=_BLUE, capsize=4, markersize=7)
    for match in ordered:
        ax.annotate(
            f"n={match.games}",
            (match.exploration_a or 0.0, match.score_a),
            textcoords="offset points",
            xytext=(0, 8),
            ha="center",
            fontsize=8,
            color=_GRAY,
        )
    seconds = {match.seconds_a for match in ordered}
    clock = ""
    if len(seconds) == 1:
        only = next(iter(seconds))
        if only is not None:
            clock = f" at {only:g}s per move"
    _score_axis(ax, f"PUCT exploration{clock}, vs greedy", "exploration constant")
    if all(value > 0 for value in xs):
        ax.set_xscale("log")
        ax.set_xticks(xs)
        ax.set_xticklabels([f"{value:g}" for value in xs])
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return path


def _rollouts(matches: list[MatchSummary], path: Path) -> Path:
    ordered = sorted(
        matches,
        key=lambda match: (
            match.rollout_depth_a or 0,
            match.rollout_policy_a or "",
        ),
    )
    labels = [
        f"{match.rollout_depth_a} ply, {match.rollout_policy_a} (n={match.games})"
        for match in ordered
    ]
    ys = [match.score_a for match in ordered]
    lower = [match.score_a - match.ci_low for match in ordered]
    upper = [match.ci_high - match.score_a for match in ordered]
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    positions = range(len(ordered))
    ax.barh(list(positions), ys, color=_BLUE, height=0.7)
    ax.errorbar(ys, list(positions), xerr=[lower, upper], fmt="none", ecolor="black", capsize=3)
    ax.set_yticks(list(positions), labels)
    ax.axvline(0.5, color=_LINE, linewidth=0.8)
    ax.set_xlim(0, 1.05)
    ax.set_xlabel("score against greedy (win = 1, draw = 0.5)")
    ax.set_title("Rollout length and policy")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return path


def _elo(summary: Summary, path: Path) -> Path:
    ordered = sorted(summary.players, key=lambda player: player.elo)
    labels: list[str] = []
    for player in ordered:
        label = player.name
        if player.elo_ci_collapsed:
            label += " *"
        labels.append(label)
    xs = [player.elo for player in ordered]
    lower = [player.elo - player.elo_low for player in ordered]
    upper = [player.elo_high - player.elo for player in ordered]
    colors = [_GRAY if player.anchor else _BLUE for player in ordered]
    fig, ax = plt.subplots(figsize=(7.2, 5.0))
    positions = list(range(len(ordered)))
    ax.barh(positions, xs, color=colors, height=0.7)
    ax.errorbar(xs, positions, xerr=[lower, upper], fmt="none", ecolor="black", capsize=3)
    ax.set_yticks(positions, labels)
    ax.axvline(0, color=_LINE, linewidth=0.8)
    ax.set_xlabel(f"Elo vs {summary.elo_anchor} (anchor = 0, prior sd {summary.elo_prior_sd:g})")
    ax.set_title("Elo fitted to every game in the log")
    any_collapsed = any(player.elo_ci_collapsed for player in ordered)
    if any_collapsed:
        fig.text(
            0.01,
            0.01,
            "* every game had the same score, so the bootstrap bar has no width",
            fontsize=8,
            color=_GRAY,
        )
        fig.tight_layout(rect=(0, 0.04, 1, 1))
    else:
        fig.tight_layout()
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return path


def _score_axis(ax: Axes, title: str, xlabel: str) -> None:
    ax.axhline(0.5, color=_LINE, linewidth=0.8)
    ax.set_ylim(-0.05, 1.12)
    ax.set_ylabel("score (win = 1, draw = 0.5)")
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _sims(mean: float | None) -> str:
    if mean is None:
        return "no search"
    return f"~{mean:.0f} sims"
