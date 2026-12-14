"""Terminal play, bot matches, and a UHP session.

Examples::

    python -m mcts play --human white --iterations 80
    python -m mcts match --white mcts --black greedy --games 4 --iterations 40
    python -m mcts evaluate --opponent random --games 12 --iterations 40
    python -m mcts bench
    python -m mcts uhp
"""

from __future__ import annotations

import argparse
import sys

from game.notation import NotationError, format_move
from game.pieces import Color
from game.state import GameState, IllegalMoveError, Result

from mcts.bench import describe_hardware, playouts_per_second
from mcts.bots import Bot, GreedyBot, MCTSBot, RandomBot
from mcts.match import SeriesResult, play_game, score_interval
from mcts.uhp import Engine


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m mcts", description="Hive MCTS bots")
    sub = parser.add_subparsers(dest="command", required=True)

    play = sub.add_parser("play", help="human against a bot, ASCII board")
    play.add_argument("--human", choices=("white", "black"), default="white")
    play.add_argument("--bot", choices=("mcts", "greedy", "random"), default="mcts")
    play.add_argument("--iterations", type=int, default=80)
    play.add_argument("--rollout-depth", type=int, default=4)
    play.add_argument("--seed", type=int, default=0)

    match = sub.add_parser("match", help="one or more bot-versus-bot games")
    match.add_argument("--white", choices=("mcts", "greedy", "random"), default="mcts")
    match.add_argument("--black", choices=("mcts", "greedy", "random"), default="random")
    match.add_argument("--games", type=int, default=1)
    match.add_argument("--iterations", type=int, default=40)
    match.add_argument("--rollout-depth", type=int, default=4)
    match.add_argument("--max-plies", type=int, default=80)
    match.add_argument("--seed", type=int, default=0)

    evaluate = sub.add_parser("evaluate", help="N games, alternating colors, with a CI")
    evaluate.add_argument("--opponent", choices=("random", "greedy", "mcts"), default="random")
    evaluate.add_argument("--games", type=int, default=12)
    evaluate.add_argument("--iterations", type=int, default=40)
    evaluate.add_argument("--opponent-iterations", type=int, default=10)
    evaluate.add_argument("--rollout-depth", type=int, default=4)
    evaluate.add_argument(
        "--seconds",
        type=float,
        default=None,
        help="wall-clock budget per move; when set, iterations is only a cap",
    )
    evaluate.add_argument("--max-plies", type=int, default=80)
    evaluate.add_argument("--seed", type=int, default=0)

    bench = sub.add_parser(
        "bench",
        help="reference-engine rollouts per second (see also python -m mcts.benchmark)",
    )
    bench.add_argument("--seconds", type=float, default=1.0)
    bench.add_argument("--depth", type=int, default=24)

    sub.add_parser("uhp", help="UHP engine on stdin/stdout")

    args = parser.parse_args(argv)
    if args.command == "play":
        return _play(args)
    if args.command == "match":
        return _match(args)
    if args.command == "evaluate":
        return _evaluate(args)
    if args.command == "bench":
        return _bench(args)
    return _uhp()


def _play(args: argparse.Namespace) -> int:
    human_color = Color.WHITE if args.human == "white" else Color.BLACK
    bot = _make(args.bot, args.iterations, args.rollout_depth, args.seed)
    state = GameState()
    while not state.is_terminal():
        print(state.render())
        print()
        if state.color_to_move is human_color:
            if not _human_turn(state):
                return 0
        else:
            move = bot.choose(state)
            text = format_move(move, state.board)
            print(f"Bot plays {text}")
            state.apply(move, record=True)
    print(state.render())
    return 0


def _human_turn(state: GameState) -> bool:
    """Read one legal move. Return False when the human quits."""
    while True:
        try:
            line = input("Your move (UHP, 'moves', or 'quit'): ").strip()
        except EOFError:
            return False
        if line.lower() in {"quit", "exit"}:
            return False
        if line.lower() == "moves":
            print(";".join(state.legal_move_strings()))
            continue
        try:
            state.play(line)
        except (NotationError, IllegalMoveError) as exc:
            print(f"illegal: {exc}")
            continue
        return True


def _match(args: argparse.Namespace) -> int:
    series = _alternating(
        args.white,
        args.black,
        games=args.games,
        iterations=args.iterations,
        opponent_iterations=args.iterations,
        rollout_depth=args.rollout_depth,
        max_plies=args.max_plies,
        seed=args.seed,
        alternate=False,
    )
    _print_series(f"{args.white} vs {args.black}", series)
    return 0


def _evaluate(args: argparse.Namespace) -> int:
    series = _alternating(
        "mcts",
        args.opponent,
        games=args.games,
        iterations=args.iterations,
        opponent_iterations=args.opponent_iterations,
        rollout_depth=args.rollout_depth,
        max_plies=args.max_plies,
        seed=args.seed,
        alternate=True,
        seconds=args.seconds,
    )
    _print_series(
        f"MCTS({args.iterations}) vs {args.opponent}({args.opponent_iterations}), alternating",
        series,
    )
    print(describe_hardware())
    return 0


def _alternating(
    kind_a: str,
    kind_b: str,
    *,
    games: int,
    iterations: int,
    opponent_iterations: int,
    rollout_depth: int,
    max_plies: int,
    seed: int,
    alternate: bool,
    seconds: float | None = None,
) -> SeriesResult:
    """Fresh bots each game so a seeded MCTS does not replay one opening forever."""
    wins_a = draws = wins_b = 0
    points: list[float] = []
    reasons: dict[str, int] = {}
    for index in range(games):
        bot_a = _make(kind_a, iterations, rollout_depth, seed + index, seconds)
        bot_b = _make(kind_b, opponent_iterations, rollout_depth, seed + 1000 + index, None)
        a_is_white = (not alternate) or index % 2 == 0
        if a_is_white:
            record = play_game(bot_a, bot_b, max_plies=max_plies)
        else:
            record = play_game(bot_b, bot_a, max_plies=max_plies)
        if record.result is Result.DRAW:
            points.append(0.5)
            draws += 1
        else:
            white_won = record.result is Result.WHITE_WINS
            a_won = white_won if a_is_white else not white_won
            points.append(1.0 if a_won else 0.0)
            if a_won:
                wins_a += 1
            else:
                wins_b += 1
        reasons[record.reason] = reasons.get(record.reason, 0) + 1
    score, low, high = score_interval(points)
    return SeriesResult(
        games=games,
        wins_a=wins_a,
        draws=draws,
        wins_b=wins_b,
        score=score,
        ci_low=low,
        ci_high=high,
        reasons=tuple(sorted(reasons.items())),
    )


def _print_series(title: str, series: SeriesResult) -> None:
    print(title)
    print(
        f"  {series.wins_a} wins, {series.draws} draws, {series.wins_b} losses "
        f"over {series.games} games"
    )
    print(f"  score {series.score:.3f}  95% CI [{series.ci_low:.3f}, {series.ci_high:.3f}]")
    if series.reasons:
        print("  endings: " + ", ".join(f"{name}={count}" for name, count in series.reasons))


def _make(
    kind: str,
    iterations: int,
    rollout_depth: int,
    seed: int,
    seconds: float | None = None,
) -> Bot:
    if kind == "random":
        return RandomBot(seed=seed)
    if kind == "greedy":
        return GreedyBot()
    if seconds is not None:
        return MCTSBot(iterations=None, time_limit=seconds, rollout_depth=rollout_depth, seed=seed)
    return MCTSBot(iterations=iterations, rollout_depth=rollout_depth, seed=seed)


def _bench(args: argparse.Namespace) -> int:
    """Rollouts per second on the reference engine.

    ``--seconds`` and ``--depth`` used to be parsed and then ignored, and this
    command printed the reference-versus-fast table instead. That table is
    ``python -m mcts.benchmark``.
    """
    if args.seconds <= 0:
        print("bench: --seconds must be positive", file=sys.stderr)
        return 2
    if args.depth < 0:
        print("bench: --depth must be non-negative", file=sys.stderr)
        return 2
    rate = playouts_per_second(seconds=args.seconds, rollout_depth=args.depth)
    print(
        f"{rate:.1f} rollouts/second "
        f"(depth {args.depth}, {args.seconds:g}s sample, reference engine)"
    )
    print(describe_hardware())
    return 0


def _uhp() -> int:
    engine = Engine(seed=0)
    print(engine.reply("info"), end="")
    for line in sys.stdin:
        print(engine.reply(line), end="")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
