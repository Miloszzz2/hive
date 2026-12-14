"""Play a config, then write the summary, plots, and game notes.

Examples::

    python -m experiments run --config experiments/configs/stage4.json --out experiments/results
    python -m experiments plot --out experiments/results
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from experiments.config import load_config
from experiments.rows import load_jsonl
from experiments.runner import play_config
from experiments.summary import build_summary, load_meta


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m experiments")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="play the config and write results")
    run.add_argument("--config", type=Path, required=True)
    run.add_argument("--out", type=Path, required=True)
    run.add_argument("--workers", type=int, default=None)
    run.add_argument("--fresh", action="store_true", help="delete previous results in --out")
    run.add_argument(
        "--matches",
        default="",
        help="comma-separated match ids to play; default is the whole config",
    )
    run.add_argument(
        "--skip-plots",
        action="store_true",
        help="only write the game log (plots need the full set of finished games)",
    )

    plot = sub.add_parser("plot", help="rebuild summary.json, plots, and traces from the log")
    plot.add_argument("--out", type=Path, required=True)

    args = parser.parse_args(argv)
    if args.command == "run":
        return _run(args)
    if args.command == "plot":
        publish(args.out)
        return 0
    return 2


def publish(out: Path) -> None:
    """Summarise ``out`` and write ``summary.json``, ``figures/``, and ``traces.md``."""
    from experiments.plots import render
    from experiments.trace import render_traces

    rows = load_jsonl(out / "games.jsonl")
    meta = load_meta(out / "meta.json")
    summary = build_summary(rows, meta)
    summary_path = out / "summary.json"
    summary_path.write_text(json.dumps(summary.to_json(), indent=2) + "\n", encoding="utf-8")
    figures = out / "figures"
    written = render(summary, figures)
    traces = render_traces(rows)
    (out / "traces.md").write_text(traces, encoding="utf-8")
    print(f"wrote {summary_path}", flush=True)
    for path in written:
        print(f"wrote {path}", flush=True)
    print(f"wrote {out / 'traces.md'}", flush=True)


def _run(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    only: set[str] | None = None
    if str(args.matches).strip():
        only = {part.strip() for part in str(args.matches).split(",") if part.strip()}
        known = {match.id for match in config.matches}
        unknown = only - known
        if unknown:
            print(f"unknown match ids: {sorted(unknown)}", file=sys.stderr)
            return 2
    play_config(config, args.out, workers=args.workers, fresh=bool(args.fresh), only=only)
    if not args.skip_plots:
        publish(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
