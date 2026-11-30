"""MCP tool tests: new_game, get_state, legal_moves, play_move, bot_move."""

import asyncio
import json

import pytest

from checkers.api.sessions import SessionStore
from checkers.engine.board import Board
from checkers.engine.game import Game
from checkers.engine.pieces import Color, Piece
from checkers.mcp_server import server


@pytest.fixture(autouse=True)
def fresh_store(monkeypatch):
    monkeypatch.setattr(server, "store", SessionStore())


def board_with(placements):
    board = Board()
    for row, col, piece in placements:
        board.set(row, col, piece)
    return board


def test_new_game_returns_id_state_and_board_text():
    view = server.new_game(color="red", vs_bot=True, bot_depth=3)
    assert view["id"]
    assert view["human_color"] == "red"
    assert view["game"]["turn"] == "black"
    assert view["game"]["status"] == "ongoing"
    lines = view["board_text"].splitlines()
    assert lines[0] == "   a  b  c  d  e  f  g  h"
    assert lines[1].startswith("8") and "b" in lines[1]
    assert lines[8].startswith("1") and "r" in lines[8]
    assert len(lines) == 10


def test_new_game_rejects_bad_arguments():
    with pytest.raises(ValueError, match="color"):
        server.new_game(color="green")
    with pytest.raises(ValueError, match="bot_depth"):
        server.new_game(bot_depth=0)


def test_get_state_unknown_game():
    with pytest.raises(ValueError, match="unknown game id"):
        server.get_state("nope")


def test_legal_moves_initial_position():
    game_id = server.new_game()["id"]
    data = server.legal_moves(game_id)
    assert data["turn"] == "black"
    assert len(data["notations"]) == 7
    assert "b6-c5" in data["notations"]
    assert data["moves"][0]["captures"] == []


def test_play_move_by_notation_then_bot_replies():
    game_id = server.new_game(color="black", vs_bot=True, bot_depth=2)["id"]
    state = server.play_move(game_id, "b6-c5")
    assert state["game"]["turn"] == "red"
    assert state["game"]["history"] == [{"start": "b6", "path": ["c5"], "captures": []}]
    assert "board_text" in state
    state = server.bot_move(game_id)
    assert state["bot_move"]
    assert state["game"]["turn"] == "black"
    assert len(state["game"]["history"]) == 2


def test_play_move_rejects_illegal_and_malformed():
    game_id = server.new_game()["id"]
    # Well-formed but illegal: it is black's turn, a3-b4 is a red move.
    with pytest.raises(ValueError, match="illegal move"):
        server.play_move(game_id, "a3-b4")
    # Malformed notation.
    with pytest.raises(ValueError, match="invalid move notation"):
        server.play_move(game_id, "zz")
    with pytest.raises(ValueError, match="invalid move notation"):
        server.play_move(game_id, "b6-d4")  # two squares with a quiet-move separator


def test_bot_move_errors():
    not_vs_bot = server.new_game(color="black", vs_bot=False)["id"]
    with pytest.raises(ValueError, match="not against the bot"):
        server.bot_move(not_vs_bot)
    human_turn = server.new_game(color="black", vs_bot=True, bot_depth=1)["id"]
    with pytest.raises(ValueError, match="not the bot's turn"):
        server.bot_move(human_turn)
    with pytest.raises(ValueError, match="unknown game id"):
        server.bot_move("nope")


def test_game_over_through_mcp_tools():
    session = server.store.create()
    session.game = Game(
        board=board_with(
            [(2, 3, Piece.man(Color.BLACK)), (3, 2, Piece.man(Color.RED))]
        ),
        turn=Color.BLACK,
    )
    state = server.play_move(session.id, "d6xb4")
    assert state["game"]["status"] == "black_wins"
    assert state["game"]["history"][0]["captures"] == ["c5"]
    with pytest.raises(ValueError, match="game is over"):
        server.play_move(session.id, "b6-c5")


def test_tools_are_registered_on_the_mcp_server():
    tools = asyncio.run(server.mcp.list_tools())
    assert {t.name for t in tools} == {
        "new_game",
        "get_state",
        "legal_moves",
        "play_move",
        "bot_move",
        "preview_move",
        "threats",
        "export_game",
    }


def test_preview_move_tool_is_read_only():
    game_id = server.new_game(color="black", vs_bot=True, bot_depth=2)["id"]
    data = server.preview_move(game_id, "b6-c5")
    assert data["notation"] == "b6-c5"
    assert data["turn"] == "red"
    assert data["captures"] == []
    assert data["opponent_captures"] == []
    assert data["safe"] is True
    assert len(data["board"]) == 8 and "board_text" in data
    # The game itself is untouched: nothing played, still black to move.
    state = server.get_state(game_id)
    assert state["game"]["history"] == []
    assert state["game"]["turn"] == "black"


def test_preview_move_tool_lists_opponent_replies():
    session = server.store.create()
    session.game = Game(
        board=board_with(
            [(4, 3, Piece.man(Color.BLACK)), (6, 5, Piece.man(Color.RED))]  # d4 vs f2
        ),
        turn=Color.BLACK,
    )
    data = server.preview_move(session.id, "d4-e3")
    assert data["opponent_captures"] == ["f2xd4"]
    assert data["opponent_capture_moves"] == [
        {"start": "f2", "path": ["d4"], "captures": ["e3"]}
    ]
    assert data["lost_pieces"] == ["e3"]
    assert data["safe"] is False
    assert server.get_state(session.id)["game"]["history"] == []  # not played


def test_preview_move_tool_errors():
    game_id = server.new_game()["id"]
    with pytest.raises(ValueError, match="unknown game id"):
        server.preview_move("nope", "b6-c5")
    with pytest.raises(ValueError, match="invalid move notation"):
        server.preview_move(game_id, "zz")
    with pytest.raises(ValueError, match="illegal move"):
        server.preview_move(game_id, "a3-b4")  # black to move
    # Finished game: black captures red's last piece, then preview refuses.
    session = server.store.create()
    session.game = Game(
        board=board_with([(2, 3, Piece.man(Color.BLACK)), (3, 2, Piece.man(Color.RED))]),
        turn=Color.BLACK,
    )
    server.play_move(session.id, "d6xb4")
    with pytest.raises(ValueError, match="game is over"):
        server.preview_move(session.id, "b6-c5")


def test_threats_tool():
    game_id = server.new_game()["id"]
    data = server.threats(game_id)
    assert data["turn"] == "black"
    assert data["hanging"] == []
    assert data["attackable"] == []
    assert "board_text" in data and len(data["board"]) == 8

    session = server.store.create()
    session.game = Game(
        board=board_with(
            [
                (2, 1, Piece.man(Color.BLACK)),  # b6
                (3, 2, Piece.man(Color.RED)),    # c5
                (3, 0, Piece.man(Color.RED)),    # a5
            ]
        ),
        turn=Color.BLACK,
    )
    data = server.threats(session.id)
    assert data["attackable"] == [{"square": "c5", "moves": ["b6xd4"]}]
    assert data["hanging"][0]["square"] == "b6"
    assert set(data["hanging"][0]["attackers"]) == {"c5xa7", "a5xc7"}
    with pytest.raises(ValueError, match="unknown game id"):
        server.threats("nope")


def test_call_tool_over_the_protocol():
    result = asyncio.run(server.mcp.call_tool("new_game", {"color": "red", "bot_depth": 2}))
    payload = result if isinstance(result, dict) else json.loads(result[0].text)
    assert "id" in payload
    game_id = payload["id"]
    result = asyncio.run(server.mcp.call_tool("play_move", {"game_id": game_id, "notation": "b6-c5"}))
    # black is the bot here? no: caller is red, so black (bot) is to move; play as black is fine
    payload = result if isinstance(result, dict) else json.loads(result[0].text)
    assert payload["game"]["turn"] == "red"
    result = asyncio.run(server.mcp.call_tool("preview_move", {"game_id": game_id, "notation": "a3-b4"}))
    payload = result if isinstance(result, dict) else json.loads(result[0].text)
    assert payload["notation"] == "a3-b4" and payload["turn"] == "black"
    result = asyncio.run(server.mcp.call_tool("threats", {"game_id": game_id}))
    payload = result if isinstance(result, dict) else json.loads(result[0].text)
    assert payload["turn"] == "red" and payload["hanging"] == []


def test_export_game_tool_returns_the_export_dict():
    game_id = server.new_game(color="black", vs_bot=True, bot_depth=1)["id"]
    server.play_move(game_id, "b6-c5")
    data = server.export_game(game_id)
    json.dumps(data)  # must be JSON-serializable
    assert data["format"] == "checkers-game"
    assert data["version"] == 1
    assert data["moves"] == ["b6-c5"]
    assert data["result"] == "ongoing"
    assert data["winner"] is None
    assert data["state"]["turn"] == "red"
    assert data["state"]["history"] == [{"start": "b6", "path": ["c5"], "captures": []}]
    # Exporting is read-only: the game itself is unchanged.
    assert server.get_state(game_id)["game"]["history"] == [
        {"start": "b6", "path": ["c5"], "captures": []}
    ]


def test_export_game_tool_writes_a_loadable_file(tmp_path):
    from checkers.engine.history import load_game

    game_id = server.new_game()["id"]
    server.play_move(game_id, "b6-c5")
    path = str(tmp_path / "export.json")
    data = server.export_game(game_id, path=path)
    with open(path, encoding="utf-8") as fh:
        assert json.load(fh) == data
    loaded = load_game(path)
    assert [m.notation() for m in loaded.history] == ["b6-c5"]
    assert loaded.turn is Color.RED


def test_export_game_tool_unknown_game():
    with pytest.raises(ValueError, match="unknown game id"):
        server.export_game("nope")
