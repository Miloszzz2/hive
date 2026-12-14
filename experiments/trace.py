"""Replay saved games and note queen-ring changes.

A ring is how many of the six hexes around a queen are occupied. None means
that queen is still in hand. Leaving a high ring is the usual way a short
rollout wastes a surround: the piece that was holding a neighbour walks off.
"""

from __future__ import annotations

from dataclasses import dataclass

from game.pieces import Color
from game.state import GameState

from experiments.rows import GameRow

_MAIN = {"mcts-0.1s", "mcts-0.5s", "mcts-1s", "mcts-5s", "greedy"}


@dataclass(frozen=True, slots=True)
class PlyNote:
    """The board after one recorded move."""

    ply: int
    move: str
    side: str
    white_ring: int | None
    black_ring: int | None
    result: str | None


def ring_trace(moves: tuple[str, ...] | list[str]) -> list[PlyNote]:
    """Replay UHP moves from the opening and record both queen rings."""
    state = GameState()
    notes: list[PlyNote] = []
    for text in moves:
        state.play(text)
        side = "White" if state.ply % 2 == 1 else "Black"
        result = None if state.result is None else state.result.value
        notes.append(
            PlyNote(
                ply=state.ply,
                move=text,
                side=side,
                white_ring=_ring(state, Color.WHITE),
                black_ring=_ring(state, Color.BLACK),
                result=result,
            )
        )
    return notes


def abandonments(notes: list[PlyNote]) -> list[str]:
    """Moves that reduced a queen ring that was already at 3 or more."""
    found: list[str] = []
    previous_white: int | None = None
    previous_black: int | None = None
    for note in notes:
        if note.side == "White":
            found.extend(_drop("White", "Black's queen", previous_black, note.black_ring, note))
        else:
            found.extend(_drop("Black", "White's queen", previous_white, note.white_ring, note))
        previous_white = note.white_ring
        previous_black = note.black_ring
    return found


def render_traces(rows: list[GameRow], *, limit: int = 8) -> str:
    """Markdown for a few losses and draws, one game per match when possible."""
    chosen = _choose(rows, limit)
    if not chosen:
        return "# Games worth reading\n\nNo MCTS losses or draws were in this log.\n"
    lines = [
        "# Games worth reading",
        "",
        "Losses and draws involving an MCTS bot, rules finishes first.",
        "A ring is occupied hexes next to that queen. A blank ring means she",
        "is still in hand. 'Walked off' means the player to move lowered the",
        "opponent's ring after it had already reached 3.",
        "",
    ]
    for row in chosen:
        lines.extend(_one_game(row))
    return "\n".join(lines).rstrip() + "\n"


def _choose(rows: list[GameRow], limit: int) -> list[GameRow]:
    interesting = [row for row in rows if _mcts_did_not_win(row)]
    interesting.sort(key=_rank, reverse=True)
    chosen: list[GameRow] = []
    seen: set[str] = set()
    for row in interesting:
        if row.match_id in seen:
            continue
        chosen.append(row)
        seen.add(row.match_id)
        if len(chosen) >= limit:
            break
    return chosen


def _mcts_did_not_win(row: GameRow) -> bool:
    if row.kind_a == "mcts" and row.score_a < 1.0:
        return True
    return row.kind_b == "mcts" and row.score_a > 0.0


def _rank(row: GameRow) -> tuple[int, int, int]:
    rules_loss = int(row.reason == "rules" and _someone_lost(row))
    main = int(row.player_a in _MAIN or row.player_b in _MAIN)
    return rules_loss, main, row.plies


def _someone_lost(row: GameRow) -> bool:
    """True when the game has a winner, so a bot actually lost."""
    return row.result in {"WhiteWins", "BlackWins"}


def _one_game(row: GameRow) -> list[str]:
    white = row.player_a if row.a_white else row.player_b
    black = row.player_b if row.a_white else row.player_a
    notes = ring_trace(row.moves)
    walked = abandonments(notes)
    lines = [
        f"## {row.game_id}",
        "",
        f"White: {white}. Black: {black}.",
        (
            f"Result: {row.result} ({row.reason}), {row.plies} plies, "
            f"score for {row.player_a} = {row.score_a:g}."
        ),
        f"Final rings: white {_fmt(row.white_ring)}, black {_fmt(row.black_ring)}.",
        "",
    ]
    if walked:
        lines.append("Walked off a ring:")
        lines.extend(f"- {note}" for note in walked)
        lines.append("")
    else:
        lines.append("No ring of 3 or more was reduced.")
        lines.append("")
    lines.append("```")
    for note in notes:
        lines.append(
            f"{note.ply:3d} {note.side:<5} {note.move}  "
            f"W={_fmt(note.white_ring)} B={_fmt(note.black_ring)}"
        )
    lines.append("```")
    lines.append("")
    return lines


def _drop(
    mover: str,
    queen: str,
    before: int | None,
    after: int | None,
    note: PlyNote,
) -> list[str]:
    if before is None or after is None or before < 3 or after >= before:
        return []
    return [f"ply {note.ply} {mover} `{note.move}`: {queen} ring {before} -> {after}"]


def _ring(state: GameState, color: Color) -> int | None:
    pos = state.queen_position(color)
    if pos is None:
        return None
    cells = state.board.cells
    return sum(1 for neighbor in pos.get_neighbors() if neighbor in cells)


def _fmt(value: int | None) -> str:
    if value is None:
        return "-"
    return str(value)
