"""The HTTP API asks the rules engine; it does not invent moves."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from server.app import app, store


@pytest.fixture(autouse=True)
def _empty_store() -> None:
    store.games.clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_new_game_lists_engine_moves_and_plays_one(client: TestClient) -> None:
    created = client.post("/api/games", json={"mode": "human_human"}).json()
    spellings = {move["uhp"] for move in created["legal"]}
    assert "wS1" in spellings
    assert "wQ" in spellings
    assert created["to_move"] == "white"
    assert created["stacks"] == []

    played = client.post(f"/api/games/{created['id']}/moves", json={"move": "wS1"}).json()
    assert played["to_move"] == "black"
    assert played["history"] == ["wS1"]
    assert played["stacks"] == [
        {
            "q": 0,
            "r": 0,
            "height": 1,
            "pieces": [{"id": "wS1", "color": "white", "kind": "S", "number": 1}],
        }
    ]
    assert played["last_dest"] == {"q": 0, "r": 0}
    assert any(move["uhp"] == "bS1 -wS1" for move in played["legal"])


def test_illegal_move_is_rejected(client: TestClient) -> None:
    game = client.post("/api/games", json={"mode": "human_human"}).json()
    response = client.post(f"/api/games/{game['id']}/moves", json={"move": "wS2"})
    assert response.status_code == 400
    again = client.get(f"/api/games/{game['id']}").json()
    assert again["ply"] == 0


def test_undo_returns_to_the_opening(client: TestClient) -> None:
    game = client.post("/api/games", json={"mode": "human_human"}).json()
    game_id = game["id"]
    client.post(f"/api/games/{game_id}/moves", json={"move": "wS1"})
    undone = client.post(f"/api/games/{game_id}/undo").json()
    assert undone["ply"] == 0
    assert undone["history"] == []
    assert undone["stacks"] == []
    empty = client.post(f"/api/games/{game_id}/undo")
    assert empty.status_code == 400


def test_uhp_export_and_import_roundtrip(client: TestClient) -> None:
    game = client.post("/api/games", json={"mode": "human_human"}).json()
    game_id = game["id"]
    client.post(f"/api/games/{game_id}/moves", json={"move": "wA1"})
    client.post(f"/api/games/{game_id}/moves", json={"move": "bQ -wA1"})
    exported = client.get(f"/api/games/{game_id}/uhp").json()["game"]
    other = client.post("/api/games", json={"mode": "human_bot", "human_color": "black"}).json()
    imported = client.post(f"/api/games/{other['id']}/uhp", json={"game": exported}).json()
    assert imported["history"] == ["wA1", "bQ -wA1"]
    assert imported["to_move"] == "white"
    assert {stack["pieces"][0]["id"] for stack in imported["stacks"]} == {"wA1", "bQ"}


def test_bot_plays_its_turn_and_human_vs_human_refuses(client: TestClient) -> None:
    game = client.post(
        "/api/games",
        json={"mode": "human_bot", "human_color": "white", "think_seconds": 0.05},
    ).json()
    assert game["bot_to_move"] is False
    client.post(f"/api/games/{game['id']}/moves", json={"move": "wS1"})
    answered = client.post(f"/api/games/{game['id']}/bot").json()
    assert answered["ply"] == 2
    assert answered["to_move"] == "white"
    assert answered["history"][0] == "wS1"
    assert answered["history"][1].startswith("b")

    people = client.post("/api/games", json={"mode": "human_human"}).json()
    refused = client.post(f"/api/games/{people['id']}/bot")
    assert refused.status_code == 400


def test_missing_game_is_404(client: TestClient) -> None:
    assert client.get("/api/games/missing").status_code == 404
