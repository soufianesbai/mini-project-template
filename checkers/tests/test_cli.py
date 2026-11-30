"""CLI tests: one-shot file commands (new/show/moves/play/bot/export), replay, --json, errors."""

import json
import random

from checkers.cli.main import main
from checkers.engine.game import Game, GameStatus
from checkers.engine.pieces import Color, Piece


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


def _save_handcrafted(path, placements, turn):
    """Write a saved game file from (row, col, piece) placements."""
    from checkers.api.sessions import Session, session_view
    from checkers.engine.board import Board
    from checkers.engine.game import Game

    board = Board()
    for row, col, piece in placements:
        board.set(row, col, piece)
    session = Session(game=Game(board=board, turn=turn), human_color=Color.BLACK)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(session_view(session), fh)


def test_preview_command_is_read_only(tmp_path, capsys):
    f = str(tmp_path / "g.json")
    assert main(["new", "--file", f]) == 0
    before = open(f, encoding="utf-8").read()

    assert main(["preview", "b6-c5", "--file", f]) == 0
    out = capsys.readouterr().out
    assert "preview b6-c5" in out and "then red to move" in out
    assert "a  b  c  d  e  f  g  h" in out  # the position after the move is drawn
    assert "no capture available to the opponent in reply — safe" in out
    assert open(f, encoding="utf-8").read() == before  # preview did not save

    assert main(["preview", "b6-c5", "--file", f, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["notation"] == "b6-c5"
    assert data["turn"] == "red"
    assert data["captures"] == []
    assert data["opponent_captures"] == []
    assert data["safe"] is True
    assert len(data["board"]) == 8 and "board_text" in data


def test_preview_command_shows_opponent_replies(tmp_path, capsys):
    f = str(tmp_path / "g.json")
    # Black man d4, red man f2: after d4-e3 the opponent answers f2xe3xd4.
    _save_handcrafted(
        f, [(4, 3, Piece.man(Color.BLACK)), (6, 5, Piece.man(Color.RED))], Color.BLACK
    )
    assert main(["preview", "d4-e3", "--file", f]) == 0
    out = capsys.readouterr().out
    assert "opponent can capture in reply: f2xd4" in out
    assert "your pieces at risk: e3" in out
    assert read_saved(f)["game"]["history"] == []  # the move was not actually played

    assert main(["preview", "d4-e3", "--file", f, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["opponent_captures"] == ["f2xd4"]
    assert data["lost_pieces"] == ["e3"]
    assert data["safe"] is False


def test_preview_and_threats_errors(tmp_path, capsys):
    f = str(tmp_path / "g.json")
    assert main(["preview", "b6-c5", "--file", f]) == 2
    assert "no saved game" in capsys.readouterr().err
    assert main(["threats", "--file", f]) == 2
    assert "no saved game" in capsys.readouterr().err

    main(["new", "--file", f])
    assert main(["preview", "zz", "--file", f]) == 2
    assert "invalid move notation" in capsys.readouterr().err
    assert main(["preview", "a3-b4", "--file", f]) == 2  # illegal: black to move
    assert "illegal move" in capsys.readouterr().err

    # Game over: preview refuses.
    _save_handcrafted(
        f, [(2, 3, Piece.man(Color.BLACK)), (3, 2, Piece.man(Color.RED))], Color.BLACK
    )
    assert main(["play", "d6xb4", "--file", f]) == 0  # black wins
    assert main(["preview", "b6-c5", "--file", f]) == 2
    assert "game is over" in capsys.readouterr().err


def test_threats_command(tmp_path, capsys):
    f = str(tmp_path / "g.json")
    main(["new", "--file", f])
    assert main(["threats", "--file", f]) == 0
    out = capsys.readouterr().out
    assert "black to move" in out
    assert "hanging (opponent can capture): none" in out
    assert "attackable (you can capture): none" in out

    # Black b6 can take red c5; red c5 and a5 can both take black b6.
    _save_handcrafted(
        f,
        [
            (2, 1, Piece.man(Color.BLACK)),
            (3, 2, Piece.man(Color.RED)),
            (3, 0, Piece.man(Color.RED)),
        ],
        Color.BLACK,
    )
    assert main(["threats", "--file", f]) == 0
    out = capsys.readouterr().out
    assert "hanging (opponent can capture): b6 (by a5xc7/c5xa7)" in out
    assert "attackable (you can capture): c5 (with b6xd4)" in out

    assert main(["threats", "--file", f, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["turn"] == "black"
    assert data["attackable"] == [{"square": "c5", "moves": ["b6xd4"]}]
    assert data["hanging"][0]["square"] == "b6"
    assert set(data["hanging"][0]["attackers"]) == {"c5xa7", "a5xc7"}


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


def test_export_command_writes_portable_json(tmp_path, capsys):
    f = str(tmp_path / "game.json")
    out = str(tmp_path / "export.json")
    main(["new", "--file", f])
    main(["play", "b6-c5", "--file", f])
    main(["play", "a3-b4", "--file", f])

    assert main(["export", "--file", f, "--out", out]) == 0
    text = capsys.readouterr().out
    assert "exported 2 moves (ongoing)" in text and out in text
    data = json.loads(open(out, encoding="utf-8").read())
    assert data["format"] == "checkers-game"
    assert data["moves"] == ["b6-c5", "a3-b4"]
    assert data["result"] == "ongoing"
    assert data["winner"] is None
    # The saved game file itself is untouched by export.
    assert len(read_saved(f)["game"]["history"]) == 2

    # --json prints the export instead of the text line.
    assert main(["export", "--file", f, "--out", out, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["moves"] == ["b6-c5", "a3-b4"]

    assert main(["export", "--file", str(tmp_path / "nope.json")]) == 2
    assert "no saved game" in capsys.readouterr().err


def test_replay_steps_through_the_moves(tmp_path, capsys, monkeypatch):
    f = str(tmp_path / "game.json")
    out = str(tmp_path / "export.json")
    main(["new", "--file", f])
    main(["play", "b6-c5", "--file", f])
    main(["play", "a3-b4", "--file", f])
    main(["export", "--file", f, "--out", out])
    capsys.readouterr()  # drain the output of the setup commands

    monkeypatch.setattr("builtins.input", lambda prompt="": "")
    assert main(["replay", out]) == 0
    text = capsys.readouterr().out
    assert "replaying" in text and "2 moves" in text and "ongoing" in text
    assert "1. black plays b6-c5" in text
    assert "2. red plays a3-b4" in text
    # initial board + one per move; each drawn board has two header lines
    assert text.count("a  b  c  d  e  f  g  h") == 2 * 3
    assert "result: ongoing (game not finished)" in text

    # No source argument: replays the --file saved game directly.
    assert main(["replay", "--file", f]) == 0
    text = capsys.readouterr().out
    assert "1. black plays b6-c5" in text and "2. red plays a3-b4" in text


def test_replay_quit_and_eof_stop_gracefully(tmp_path, capsys, monkeypatch):
    f = str(tmp_path / "game.json")
    out = str(tmp_path / "export.json")
    main(["new", "--file", f])
    main(["play", "b6-c5", "--file", f])
    main(["play", "a3-b4", "--file", f])
    main(["export", "--file", f, "--out", out])

    inputs = iter(["", "q"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    assert main(["replay", out]) == 0
    text = capsys.readouterr().out
    assert "1. black plays b6-c5" in text
    assert "replay stopped" in text
    assert "2. red plays a3-b4" not in text

    def raise_eof(prompt=""):
        raise EOFError

    monkeypatch.setattr("builtins.input", raise_eof)
    assert main(["replay", out]) == 0
    assert "no more input — replay stopped" in capsys.readouterr().out


def test_replay_errors(tmp_path, capsys):
    assert main(["replay", str(tmp_path / "nope.json")]) == 2
    assert "no saved game" in capsys.readouterr().err

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"hello": "world"}), encoding="utf-8")
    assert main(["replay", str(bad)]) == 2
    assert "neither a game export nor a saved game file" in capsys.readouterr().err

    not_json = tmp_path / "not-json.json"
    not_json.write_text("nope", encoding="utf-8")
    assert main(["replay", str(not_json)]) == 2
    assert "not a JSON file" in capsys.readouterr().err


def test_replay_finished_game_shows_the_result(tmp_path, capsys, monkeypatch):
    from checkers.engine import history

    rng = random.Random(0)
    game = Game()
    while game.status is GameStatus.ONGOING:
        game.play(rng.choice(game.legal_moves()))
    out = tmp_path / "finished.json"
    history.save_game(game, out)

    monkeypatch.setattr("builtins.input", lambda prompt="": "")
    assert main(["replay", str(out)]) == 0
    text = capsys.readouterr().out
    assert f"{len(game.history)} moves" in text
    expected = f"result: {game.winner.value} wins" if game.winner else "result: draw"
    assert expected in text
