"""The stdin engine speaks the commands a UHP viewer needs."""

from mcts.uhp import Engine


def test_info_newgame_play_undo_roundtrip() -> None:
    engine = Engine(seed=0)
    info = engine.reply("info")
    assert info.startswith("id hive ")
    assert info.endswith("ok\n")
    opened = engine.reply("newgame")
    assert opened.splitlines()[0] == "Base;NotStarted;White[1]"
    moves = engine.reply("validmoves")
    listed = moves.splitlines()[0].split(";")
    assert "wS1" in listed
    assert "wQ" not in listed
    played = engine.reply("play wS1")
    assert played.splitlines()[0] == "Base;InProgress;Black[1];wS1"
    undone = engine.reply("undo")
    assert undone.splitlines()[0] == "Base;NotStarted;White[1]"


def test_bestmove_returns_a_legal_opening() -> None:
    engine = Engine(seed=1)
    engine.reply("newgame")
    answer = engine.reply("bestmove depth 1")
    move = answer.splitlines()[0]
    legal = engine.state.legal_move_strings()
    assert move in legal
    assert answer.endswith("ok\n")


def test_unknown_command_is_an_error() -> None:
    text = Engine().reply("hello")
    assert text.startswith("err ")
    assert text.endswith("ok\n")
