"""FastAPI wrapper around ``GameState`` and ``MCTSBot``.

The browser never decides whether a move is legal. It asks this process, which
asks the rules engine.

A public process caps how long the bot may think, how many games it remembers,
and how many searches run at once. Search runs on its own thread pool so one
move does not stall the event loop.
"""

from __future__ import annotations

import asyncio
import math
import os
import re
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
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
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response
from starlette.types import Scope

Mode = Literal["human_bot", "human_human", "bot_bot"]
ColorName = Literal["white", "black"]

_GAME_ID = re.compile(r"^[0-9a-f]{12}$")
_MAX_MOVE_CHARS = 80
_MAX_IMPORT_CHARS = 20_000


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a number") from exc
    if not math.isfinite(value) or value <= 0:
        raise RuntimeError(f"{name} must be a positive number")
    return value


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be an integer") from exc
    if value < 1:
        raise RuntimeError(f"{name} must be at least 1")
    return value


@dataclass
class Limits:
    """Knobs for one shared process. Read from the environment at startup."""

    max_think_seconds: float = 1.0
    min_think_seconds: float = 0.05
    max_games: int = 64
    game_ttl_seconds: float = 3600.0
    bot_workers: int = 2


def load_limits() -> Limits:
    loaded = Limits(
        max_think_seconds=_env_float("HIVE_MAX_THINK_SECONDS", 1.0),
        min_think_seconds=_env_float("HIVE_MIN_THINK_SECONDS", 0.05),
        max_games=_env_int("HIVE_MAX_GAMES", 64),
        game_ttl_seconds=_env_float("HIVE_GAME_TTL_SECONDS", 3600.0),
        bot_workers=_env_int("HIVE_BOT_WORKERS", 2),
    )
    if loaded.max_think_seconds < loaded.min_think_seconds:
        raise RuntimeError("HIVE_MAX_THINK_SECONDS must be >= HIVE_MIN_THINK_SECONDS")
    return loaded


limits = load_limits()


def clamp_think(seconds: float) -> float:
    """Fit a client clock into the process cap. The schema already rejects junk."""
    if seconds < limits.min_think_seconds:
        return limits.min_think_seconds
    if seconds > limits.max_think_seconds:
        return limits.max_think_seconds
    return seconds


class NewGameBody(BaseModel):
    mode: Mode = "human_bot"
    human_color: ColorName = "white"
    # 30s is a hard reject. The live cap (default 1s) is applied in ``clamp_think``.
    think_seconds: float = Field(default=1.0, ge=0.01, le=30)
    allow_queen_first: bool = True


class MoveBody(BaseModel):
    move: str = Field(min_length=1, max_length=_MAX_MOVE_CHARS)


class ImportBody(BaseModel):
    game: str = Field(min_length=1, max_length=_MAX_IMPORT_CHARS)


class Session:
    """One table: the engine state, who is human, and one bot per colour."""

    def __init__(self, body: NewGameBody) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.mode = body.mode
        self.human_color = body.human_color
        self.think_seconds = clamp_think(body.think_seconds)
        self.allow_queen_first = body.allow_queen_first
        self.state = GameState(allow_queen_first=body.allow_queen_first)
        self.last_dest: tuple[int, int] | None = None
        self.bots = _bots(self.think_seconds)
        self.lock = threading.Lock()
        self.touched = time.monotonic()

    def touch(self) -> None:
        self.touched = time.monotonic()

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
        self.lock = threading.Lock()

    def add(self, session: Session) -> None:
        with self.lock:
            self._evict_stale()
            if len(self.games) >= limits.max_games:
                raise HTTPException(
                    status_code=503,
                    detail="Too many games right now. Try again in a minute.",
                )
            self.games[session.id] = session

    def get(self, game_id: str) -> Session:
        if _GAME_ID.fullmatch(game_id) is None:
            raise HTTPException(status_code=404, detail="No such game.")
        with self.lock:
            self._evict_stale()
            found = self.games.get(game_id)
            if found is None:
                raise HTTPException(status_code=404, detail="No such game.")
            found.touch()
            return found

    def _evict_stale(self) -> None:
        """Drop games nobody has touched within the TTL. Caller holds ``lock``."""
        now = time.monotonic()
        ttl = limits.game_ttl_seconds
        stale = [gid for gid, session in self.games.items() if now - session.touched > ttl]
        for gid in stale:
            del self.games[gid]


class BotPool:
    """A few search threads, and a gate that refuses work past that count."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._workers = 0
        self._executor: ThreadPoolExecutor | None = None
        self._gate: threading.BoundedSemaphore | None = None

    def try_acquire(self) -> ThreadPoolExecutor | None:
        with self._lock:
            self._ensure()
            gate = self._gate
            executor = self._executor
            if gate is None or executor is None:
                raise RuntimeError("bot pool was not started")
            if not gate.acquire(blocking=False):
                return None
            return executor

    def release(self) -> None:
        with self._lock:
            if self._gate is not None:
                self._gate.release()

    def reset(self) -> None:
        """Drop the pool. Used by tests after they change ``limits.bot_workers``."""
        with self._lock:
            executor = self._executor
            self._executor = None
            self._gate = None
            self._workers = 0
        if executor is not None:
            executor.shutdown(wait=False, cancel_futures=True)

    def _ensure(self) -> None:
        workers = limits.bot_workers
        if self._executor is not None and self._workers == workers:
            return
        old = self._executor
        self._workers = workers
        self._executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="hive-bot")
        self._gate = threading.BoundedSemaphore(workers)
        if old is not None:
            old.shutdown(wait=False, cancel_futures=True)


store = Store()
bot_pool = BotPool()
app = FastAPI(title="Hive", version="0.3.0")

# Vite on :5173 proxies /api in dev. The container serves the built page on the
# same origin, so production does not need a browser origin listed here.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class SPAStaticFiles(StaticFiles):
    """Serve the built UI, and fall back to index.html for client-side paths."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        if path == "api" or path.startswith("api/") or path == "healthz":
            raise StarletteHTTPException(status_code=404)
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code != 404 or scope.get("method") not in ("GET", "HEAD"):
                raise
            if path == "index.html":
                raise
            return await super().get_response("index.html", scope)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/games")
def create_game(body: NewGameBody) -> dict[str, object]:
    session = Session(body)
    store.add(session)
    return _view(session)


@app.get("/api/games/{game_id}")
def get_game(game_id: str) -> dict[str, object]:
    return _view(store.get(game_id))


@app.post("/api/games/{game_id}/moves")
def play_move(game_id: str, body: MoveBody) -> dict[str, object]:
    session = store.get(game_id)
    with session.lock:
        _play_text(session, body.move.strip())
        return _view(session)


@app.post("/api/games/{game_id}/bot")
async def play_bot(game_id: str) -> dict[str, object]:
    session = store.get(game_id)
    executor = bot_pool.try_acquire()
    if executor is None:
        raise HTTPException(status_code=503, detail="The bot is busy. Try again in a moment.")
    try:
        return await asyncio.get_running_loop().run_in_executor(executor, _bot_turn, session)
    finally:
        bot_pool.release()


@app.post("/api/games/{game_id}/undo")
def undo_move(game_id: str) -> dict[str, object]:
    session = store.get(game_id)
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
    session = store.get(game_id)
    return {"game": session.state.game_string()}


@app.post("/api/games/{game_id}/uhp")
def import_uhp(game_id: str, body: ImportBody) -> dict[str, object]:
    session = store.get(game_id)
    with session.lock:
        return _import(session, body.game)


def _bot_turn(session: Session) -> dict[str, object]:
    with session.lock:
        session.touch()
        if not session.bot_should_move():
            raise HTTPException(status_code=400, detail="It is not a bot turn.")
        state = session.state
        move = session.bots[state.color_to_move].choose(state)
        _commit(session, move)
        return _view(session)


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


def _play_text(session: Session, text: str) -> None:
    if not text:
        raise HTTPException(status_code=400, detail="Missing move.")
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


def static_dir() -> Path | None:
    """Built UI. ``HIVE_STATIC_DIR`` wins; otherwise ``web/dist`` next to the repo."""
    override = os.environ.get("HIVE_STATIC_DIR", "").strip()
    if override:
        path = Path(override)
        if path.is_dir():
            return path
        print(
            f"HIVE_STATIC_DIR={override} is not a directory; serving the API without the UI.",
            file=sys.stderr,
        )
        return None
    dist = Path(__file__).resolve().parents[1] / "web" / "dist"
    return dist if dist.is_dir() else None


_STATIC = static_dir()
if _STATIC is not None:
    app.mount("/", SPAStaticFiles(directory=_STATIC, html=True), name="ui")
