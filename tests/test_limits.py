"""Caps for a shared public process: think time, game count, TTL, bot slots."""

from __future__ import annotations

import asyncio
import threading
import time
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from game.moves import Move
from game.state import GameState
from httpx import ASGITransport, AsyncClient
from mcts.bots import MCTSBot
from server.app import app, bot_pool, limits, store


@pytest.fixture(autouse=True)
def _fresh_limits() -> None:
    store.games.clear()
    bot_pool.reset()
    snapshot = replace(limits)
    yield
    limits.max_think_seconds = snapshot.max_think_seconds
    limits.min_think_seconds = snapshot.min_think_seconds
    limits.max_games = snapshot.max_games
    limits.game_ttl_seconds = snapshot.game_ttl_seconds
    limits.bot_workers = snapshot.bot_workers
    store.games.clear()
    bot_pool.reset()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_default_think_cap_is_one_second() -> None:
    assert limits.max_think_seconds == 1.0


def test_think_time_is_clamped_to_the_cap(client: TestClient) -> None:
    limits.max_think_seconds = 1.0
    limits.min_think_seconds = 0.05
    created = client.post(
        "/api/games",
        json={"mode": "human_human", "think_seconds": 8},
    ).json()
    assert created["think_seconds"] == 1.0
    session = store.games[created["id"]]
    assert session.bots[session.state.color_to_move].fast_searcher.time_limit == 1.0

    kept = client.post(
        "/api/games",
        json={"mode": "human_human", "think_seconds": 0.4},
    ).json()
    assert kept["think_seconds"] == pytest.approx(0.4)


def test_think_time_is_clamped_up_to_the_floor(client: TestClient) -> None:
    limits.min_think_seconds = 0.2
    limits.max_think_seconds = 1.0
    created = client.post(
        "/api/games",
        json={"mode": "human_human", "think_seconds": 0.05},
    ).json()
    assert created["think_seconds"] == pytest.approx(0.2)


def test_absurd_think_time_is_rejected(client: TestClient) -> None:
    assert client.post("/api/games", json={"think_seconds": 0}).status_code == 422
    assert client.post("/api/games", json={"think_seconds": 31}).status_code == 422
    assert client.post("/api/games", json={"think_seconds": "slow"}).status_code == 422


def test_move_and_import_length_are_rejected(client: TestClient) -> None:
    game = client.post("/api/games", json={"mode": "human_human"}).json()
    huge_move = client.post(
        f"/api/games/{game['id']}/moves",
        json={"move": "w" * 81},
    )
    assert huge_move.status_code == 422
    blank = client.post(f"/api/games/{game['id']}/moves", json={"move": "   "})
    assert blank.status_code == 400
    huge_game = client.post(
        f"/api/games/{game['id']}/uhp",
        json={"game": "wS1 " * 10_000},
    )
    assert huge_game.status_code == 422
    assert client.get("/api/games/not-a-real-id").status_code == 404


def test_game_cap_returns_503_and_keeps_existing_games(client: TestClient) -> None:
    limits.max_games = 2
    first = client.post("/api/games", json={"mode": "human_human"}).json()
    second = client.post("/api/games", json={"mode": "human_human"}).json()
    refused = client.post("/api/games", json={"mode": "human_human"})
    assert refused.status_code == 503
    assert first["id"] in store.games
    assert second["id"] in store.games
    assert client.get(f"/api/games/{first['id']}").status_code == 200


def test_stale_games_are_evicted(client: TestClient) -> None:
    limits.game_ttl_seconds = 30
    limits.max_games = 1
    first = client.post("/api/games", json={"mode": "human_human"}).json()
    store.games[first["id"]].touched = time.monotonic() - 31
    second = client.post("/api/games", json={"mode": "human_human"})
    assert second.status_code == 200
    assert first["id"] not in store.games
    assert client.get(f"/api/games/{first['id']}").status_code == 404

    fresh = second.json()
    store.games[fresh["id"]].touched = time.monotonic() - 31
    assert client.get(f"/api/games/{fresh['id']}").status_code == 404


def test_bot_slot_refuses_when_the_pool_is_full(client: TestClient) -> None:
    limits.bot_workers = 1
    bot_pool.reset()
    assert bot_pool.try_acquire() is not None
    game = client.post(
        "/api/games",
        json={"mode": "human_bot", "human_color": "black", "think_seconds": 0.05},
    ).json()
    busy = client.post(f"/api/games/{game['id']}/bot")
    assert busy.status_code == 503
    bot_pool.release()


def test_search_leaves_the_event_loop_free() -> None:
    """One search must not stop /healthz, and a second search gets 503."""
    limits.bot_workers = 1
    bot_pool.reset()
    started = threading.Event()
    release = threading.Event()

    def slow(self: MCTSBot, state: GameState) -> Move:
        del self
        started.set()
        release.wait(timeout=5)
        return state.legal_moves()[0]

    original = MCTSBot.choose
    MCTSBot.choose = slow  # type: ignore[method-assign]
    try:
        asyncio.run(_search_while_healthy(started, release))
    finally:
        release.set()
        MCTSBot.choose = original  # type: ignore[method-assign]


async def _search_while_healthy(started: threading.Event, release: threading.Event) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        created = await client.post(
            "/api/games",
            json={"mode": "human_bot", "human_color": "white", "think_seconds": 0.05},
        )
        assert created.status_code == 200
        game_id = created.json()["id"]
        moved = await client.post(f"/api/games/{game_id}/moves", json={"move": "wS1"})
        assert moved.status_code == 200

        bot_task = asyncio.create_task(client.post(f"/api/games/{game_id}/bot"))
        for _ in range(100):
            if started.is_set():
                break
            await asyncio.sleep(0.01)
        assert started.is_set()

        health = await client.get("/healthz")
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}

        other = await client.post(
            "/api/games",
            json={"mode": "human_bot", "human_color": "black", "think_seconds": 0.05},
        )
        assert other.status_code == 200
        busy = await client.post(f"/api/games/{other.json()['id']}/bot")
        assert busy.status_code == 503

        release.set()
        done = await bot_task
        assert done.status_code == 200
        assert done.json()["ply"] == 2
