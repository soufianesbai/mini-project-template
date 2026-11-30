"""Tests for game export/import/replay (checkers/engine/history.py)."""

import json
import random

import pytest

from checkers.engine import history
from checkers.engine.game import Game, GameStatus
from checkers.engine.moves import Move
from checkers.engine.pieces import Color


def play_random_game(seed=0, max_moves=1000):
    """Play random legal moves from the initial position until the game ends."""
    rng = random.Random(seed)
    game = Game()
    while game.status is GameStatus.ONGOING and len(game.history) < max_moves:
        game.play(rng.choice(game.legal_moves()))
    assert game.status is not GameStatus.ONGOING
    return game


def test_export_game_is_json_serializable_and_complete():
    game = Game()
    game.play(Move.parse("b6-c5"))
    game.play(Move.parse("a3-b4"))
    data = history.export_game(game)
    json.dumps(data)
    assert data["format"] == history.EXPORT_FORMAT
    assert data["version"] == history.EXPORT_VERSION
    assert data["moves"] == ["b6-c5", "a3-b4"]
    assert data["result"] == "ongoing"
    assert data["winner"] is None
    assert data["state"] == game.to_dict()


def test_export_finished_game_records_result():
    game = play_random_game()
    data = history.export_game(game)
    assert data["result"] == game.status.value
    if game.winner is not None:
        assert data["winner"] == game.winner.value
    else:
        assert data["winner"] is None  # draw
    assert len(data["moves"]) == len(game.history)


def test_save_and_load_roundtrip_ongoing_game(tmp_path):
    game = Game()
    for notation in ("b6-c5", "a3-b4", "c5xa3"):  # the last one is a mandatory capture
        game.play(Move.parse(notation))
    path = tmp_path / "game.json"
    data = history.save_game(game, path)
    assert json.loads(path.read_text(encoding="utf-8")) == data
    loaded = history.load_game(path)
    assert loaded == game
    assert [m.notation() for m in loaded.history] == ["b6-c5", "a3-b4", "c5xa3"]


def test_save_and_load_roundtrip_finished_game(tmp_path):
    game = play_random_game()
    path = tmp_path / "finished.json"
    history.save_game(game, path)
    loaded = history.load_game(path)
    assert loaded == game
    assert loaded.status is game.status


def test_load_rejects_tampered_state(tmp_path):
    game = Game()
    game.play(Move.parse("b6-c5"))
    path = tmp_path / "g.json"
    history.save_game(game, path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["state"]["turn"] = "black"  # no longer matches the replayed moves
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="inconsistent"):
        history.load_game(path)


def test_parse_export_rejects_bad_input():
    game = Game()
    game.play(Move.parse("b6-c5"))
    data = history.export_game(game)
    with pytest.raises(ValueError, match="format"):
        history.parse_export({"moves": []})
    with pytest.raises(ValueError, match="version"):
        history.parse_export(dict(data, version=999))
    with pytest.raises(ValueError, match="'moves'"):
        history.parse_export(dict(data, moves="b6-c5"))
    with pytest.raises(ValueError, match="'moves'"):
        history.parse_export(dict(data, moves=["b6-c5", 42]))
    with pytest.raises(ValueError, match="invalid move notation"):
        history.parse_export(dict(data, moves=["zz"]))
    with pytest.raises(ValueError, match="illegal move"):
        history.parse_export(dict(data, moves=["a3-b4"]))  # black moves first


def test_load_game_rejects_missing_and_non_json_files(tmp_path):
    with pytest.raises(ValueError, match="no exported game"):
        history.load_game(tmp_path / "nope.json")
    bad = tmp_path / "bad.json"
    bad.write_text("not json", encoding="utf-8")
    with pytest.raises(ValueError, match="not a JSON file"):
        history.load_game(bad)


def test_replay_moves_builds_a_game_from_scratch():
    moves = [Move.parse(n) for n in ("b6-c5", "a3-b4")]
    game = history.replay_moves(moves)
    assert game.turn is Color.BLACK
    assert [m.notation() for m in game.history] == ["b6-c5", "a3-b4"]


def test_replay_moves_rejects_an_illegal_sequence():
    with pytest.raises(ValueError, match="illegal move"):
        history.replay_moves([Move.parse("a3-b4")])  # black moves first
