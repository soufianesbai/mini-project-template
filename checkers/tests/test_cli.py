"""CLI tests: one-shot file commands (new/show/moves/play/bot), --json output, errors."""

import json

from checkers.cli.main import main


def read_saved(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def test_new_show_moves_play_bot_flow(tmp_path, capsys):
    f = str(tmp_path / "game.json")
    assert main(["new", "--file", f, "--color", "red", "--depth", "2"]) == 0
    data = read_saved(f)
    assert data["game"]["turn"] == "black"
    assert data["human_color"] == "red"
    assert data["vs_bot"] is True and data["bot_depth"] == 2

    assert main(["show", "--file", f]) == 0
    out = capsys.readouterr().out
    assert "a  b  c  d  e  f  g  h" in out
    assert "turn: black" in out and "status: ongoing" in out

    assert main(["moves", "--file", f]) == 0
    assert "b6-c5" in capsys.readouterr().out

    # The caller is red, so the bot (black) moves first.
    assert main(["bot", "--file", f]) == 0
    data = read_saved(f)
    assert data["game"]["turn"] == "red"
    assert len(data["game"]["history"]) == 1

    # One-shot move by notation.
    assert main(["play", "a3-b4", "--file", f]) == 0
    data = read_saved(f)
    assert data["game"]["turn"] == "black"
    assert data["game"]["history"][-1] == {
        "start": "a3",
        "path": ["b4"],
        "captures": [],
    }


def test_json_flag_outputs_machine_readable(tmp_path, capsys):
    f = str(tmp_path / "g.json")
    assert main(["new", "--file", f, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["game"]["status"] == "ongoing"
    assert "board_text" in data

    assert main(["moves", "--file", f, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert len(data["notations"]) == 7 and data["turn"] == "black"

    assert main(["play", "b6-c5", "--file", f, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["game"]["turn"] == "red"
    assert len(data["game"]["history"]) == 1

    assert main(["bot", "--file", f, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["bot_move"]
    assert data["game"]["turn"] == "black"


def test_errors_exit_2_with_message(tmp_path, capsys):
    f = str(tmp_path / "g.json")
    assert main(["show", "--file", f]) == 2
    assert "no saved game" in capsys.readouterr().err

    main(["new", "--file", f, "--two-players"])
    assert main(["bot", "--file", f]) == 2
    assert "not against the bot" in capsys.readouterr().err

    assert main(["play", "b6-d4", "--file", f]) == 2  # malformed notation
    assert "invalid move notation" in capsys.readouterr().err

    assert main(["play", "a3-b4", "--file", f]) == 2  # illegal: black to move
    assert "illegal move" in capsys.readouterr().err


def test_play_after_game_over_fails(tmp_path, capsys):
    f = str(tmp_path / "g.json")
    main(["new", "--file", f, "--depth", "1"])
    # Drive a quick game over through the file: not trivial, so just check the
    # game-over branch via a handcrafted saved file.
    from checkers.api.sessions import Session, session_view
    from checkers.engine.board import Board
    from checkers.engine.game import Game
    from checkers.engine.pieces import Color, Piece

    board = Board()
    board.set(2, 3, Piece.man(Color.BLACK))
    board.set(3, 2, Piece.man(Color.RED))
    session = Session(game=Game(board=board, turn=Color.BLACK), human_color=Color.BLACK)
    with open(f, "w", encoding="utf-8") as fh:
        json.dump(session_view(session), fh)
    assert main(["play", "d6xb4", "--file", f]) == 0  # black wins
    assert read_saved(f)["game"]["status"] == "black_wins"
    assert main(["play", "b6-c5", "--file", f]) == 2
    assert "game is over" in capsys.readouterr().err


def test_interactive_two_players(monkeypatch, capsys):
    inputs = iter(["b6-c5", "a3-b4", "bogus", "quit"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    assert main(["play", "--two-players"]) == 0
    out = capsys.readouterr().out
    assert "English draughts" in out
    assert "a  b  c  d  e  f  g  h" in out  # the board is drawn as text
    assert "rejected: invalid move notation" in out  # bad input is rejected, not fatal
    assert "game stopped" in out


def test_interactive_vs_bot(monkeypatch, capsys):
    inputs = iter(["b6-c5", "quit"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    assert main(["play", "--color", "black", "--depth", "1"]) == 0
    out = capsys.readouterr().out
    assert "bot plays" in out  # the bot answered automatically
    assert "game stopped" in out
