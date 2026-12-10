"""FastAPI wrapper around ``GameState`` and ``MCTSBot``.

The browser never decides whether a move is legal. It asks this process, which
asks the rules engine.
"""

from __future__ import annotations

import threading
import uuid
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from game.moves import Move
from game.notation import NotationError, format_move, parse_move
from game.pieces import BASE_BUGS, SUPPLY, Color, Piece
from game.state import GameState, IllegalMoveError
from mcts.bots import MCTSBot
from pydantic import BaseModel, Field

Mode = Literal["human_bot", "human_human", "bot_bot"]
ColorName = Literal["white", "black"]

_ROOT = Path(__file__).resolve().parents[1]
_DIST = _ROOT / "web" / "dist"


class NewGameBody(BaseModel):
    mode: Mode = "human_bot"
    human_color: ColorName = "white"
    think_seconds: float = Field(default=0.5, ge=0.01, le=8.0)
    allow_queen_first: bool = True


class MoveBody(BaseModel):
    move: str = Field(min_length=1)


class ImportBody(BaseModel):
    game: str = Field(min_length=1)


class Session:
    """One table: the engine state, who is human, and one bot per colour."""

    def __init__(self, body: NewGameBody) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.mode = body.mode
        self.human_color = body.human_color
        self.think_seconds = body.think_seconds
        self.allow_queen_first = body.allow_queen_first
        self.state = GameState(allow_queen_first=body.allow_queen_first)
        self.last_dest: tuple[int, int] | None = None
        self.bots = _bots(body.think_seconds)
        self.lock = threading.Lock()

    def bot_should_move(self) -> bool:
        if self.state.is_terminal():
            return False
        if self.mode == "bot_bot":
            return True
        if self.mode == "human_human":
            return False
        return self.state.color_to_move is not _color(self.human_color)


class Store:
    def __init__(self) -> None:
        self.games: dict[str, Session] = {}


store = Store()
app = FastAPI(title="Hive", version="0.3.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/games")
def create_game(body: NewGameBody) -> dict[str, object]:
    session = Session(body)
    store.games[session.id] = session
    return _view(session)


@app.get("/api/games/{game_id}")
def get_game(game_id: str) -> dict[str, object]:
    return _view(_session(game_id))


@app.post("/api/games/{game_id}/moves")
def play_move(game_id: str, body: MoveBody) -> dict[str, object]:
    session = _session(game_id)
    with session.lock:
        _play_text(session, body.move.strip())
        return _view(session)


@app.post("/api/games/{game_id}/bot")
def play_bot(game_id: str) -> dict[str, object]:
    session = _session(game_id)
    with session.lock:
        if not session.bot_should_move():
            raise HTTPException(status_code=400, detail="It is not a bot turn.")
        state = session.state
        bot = session.bots[state.color_to_move]
        move = bot.choose(state)
        _commit(session, move)
        return _view(session)


@app.post("/api/games/{game_id}/undo")
def undo_move(game_id: str) -> dict[str, object]:
    session = _session(game_id)
    with session.lock:
        if session.state.ply == 0:
            raise HTTPException(status_code=400, detail="Nothing to undo.")
        session.state.undo()
        session.last_dest = _dest_of_last(session.state, session.allow_queen_first)
        for bot in session.bots.values():
            bot.reset()
        return _view(session)


@app.get("/api/games/{game_id}/uhp")
def export_uhp(game_id: str) -> dict[str, str]:
    session = _session(game_id)
    return {"game": session.state.game_string()}


@app.post("/api/games/{game_id}/uhp")
def import_uhp(game_id: str, body: ImportBody) -> dict[str, object]:
    session = _session(game_id)
    with session.lock:
        return _import(session, body.game)


def _import(session: Session, text: str) -> dict[str, object]:
    try:
        session.state = GameState.from_game_string(
            text.strip(), allow_queen_first=session.allow_queen_first
        )
    except (NotationError, IllegalMoveError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    session.last_dest = _dest_of_last(session.state, session.allow_queen_first)
    session.bots = _bots(session.think_seconds)
    return _view(session)


def _session(game_id: str) -> Session:
    found = store.games.get(game_id)
    if found is None:
        raise HTTPException(status_code=404, detail="No such game.")
    return found


def _play_text(session: Session, text: str) -> None:
    state = session.state
    try:
        parsed = parse_move(text, state.board)
    except NotationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not state.is_legal(parsed):
        raise HTTPException(status_code=400, detail=f"Illegal move: {text}")
    _commit(session, parsed)


def _commit(session: Session, move: Move) -> None:
    if move.dest is None:
        session.last_dest = None
    else:
        session.last_dest = (move.dest.q, move.dest.r)
    session.state.apply(move)


def _bots(think_seconds: float) -> dict[Color, MCTSBot]:
    return {
        Color.WHITE: MCTSBot(iterations=None, time_limit=think_seconds, seed=1),
        Color.BLACK: MCTSBot(iterations=None, time_limit=think_seconds, seed=2),
    }


def _color(name: ColorName) -> Color:
    return Color.WHITE if name == "white" else Color.BLACK


def _view(session: Session) -> dict[str, object]:
    state = session.state
    return {
        "id": session.id,
        "mode": session.mode,
        "human_color": session.human_color,
        "think_seconds": session.think_seconds,
        "allow_queen_first": session.allow_queen_first,
        "to_move": "white" if state.color_to_move is Color.WHITE else "black",
        "turn": state.turn_number,
        "ply": state.ply,
        "result": None if state.result is None else state.result.value,
        "bot_to_move": session.bot_should_move(),
        "history": list(state.history),
        "game_string": state.game_string(),
        "last_dest": _xy(session.last_dest),
        "stacks": _stacks(state),
        "reserve": {"white": _hand(state, Color.WHITE), "black": _hand(state, Color.BLACK)},
        "legal": _legal(state),
    }


def _stacks(state: GameState) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for hex_pos in sorted(state.board.cells, key=lambda item: (item.r, item.q)):
        stack = state.board.cells[hex_pos]
        rows.append(
            {
                "q": hex_pos.q,
                "r": hex_pos.r,
                "height": len(stack),
                "pieces": [_piece(piece) for piece in stack],
            }
        )
    return rows


def _hand(state: GameState, color: Color) -> list[dict[str, object]]:
    tiles: list[dict[str, object]] = []
    for bug in BASE_BUGS:
        remaining = state.reserve[color][bug]
        placed = SUPPLY[bug] - remaining
        for number in range(placed + 1, SUPPLY[bug] + 1):
            piece = Piece(color, bug, number)
            tiles.append(_piece(piece))
    return tiles


def _legal(state: GameState) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for move in state.legal_moves():
        rows.append(
            {
                "uhp": format_move(move, state.board),
                "piece": None if move.piece is None else str(move.piece),
                "placement": move.is_placement,
                "pass": move.is_pass,
                "from": None if move.origin is None else {"q": move.origin.q, "r": move.origin.r},
                "to": None if move.dest is None else {"q": move.dest.q, "r": move.dest.r},
            }
        )
    return rows


def _piece(piece: Piece) -> dict[str, object]:
    return {
        "id": str(piece),
        "color": "white" if piece.color is Color.WHITE else "black",
        "kind": piece.kind.value,
        "number": piece.number,
    }


def _xy(point: tuple[int, int] | None) -> dict[str, int] | None:
    if point is None:
        return None
    return {"q": point[0], "r": point[1]}


def _dest_of_last(state: GameState, allow_queen_first: bool) -> tuple[int, int] | None:
    if not state.history:
        return None
    replay = GameState(allow_queen_first=allow_queen_first)
    dest: tuple[int, int] | None = None
    for text in state.history:
        parsed = parse_move(text, replay.board)
        dest = None if parsed.dest is None else (parsed.dest.q, parsed.dest.r)
        replay.apply(parsed)
    return dest


if _DIST.is_dir():
    app.mount("/", StaticFiles(directory=_DIST, html=True), name="ui")
