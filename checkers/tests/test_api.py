"""API endpoint tests plus rules-integration tests through the HTTP layer."""

import pytest
from fastapi.testclient import TestClient

from checkers.api.app import create_app
from checkers.api.sessions import SessionStore
from checkers.engine.board import Board
from checkers.engine.game import Game, GameStatus
from checkers.engine.pieces import Color, Piece


@pytest.fixture
def client():
    return TestClient(create_app(SessionStore()))


def board_with(placements):
    """Build a board from (row, col, piece) placements."""
    board = Board()
    for row, col, piece in placements:
        board.set(row, col, piece)
    return board


def create_game(client, **options) -> str:
    resp = client.post("/games", json=options)
    assert resp.status_code == 201
    return resp.json()["id"]


# --- session store ------------------------------------------------------------


def test_store_create_and_get():
    store = SessionStore()
    session = store.create(human_color=Color.RED, vs_bot=False, bot_depth=6)
    assert len(store) == 1
    assert store.get(session.id) is session
    assert session.game.status is GameStatus.ONGOING
    assert session.game.turn is Color.BLACK  # black always moves first
    assert session.human_color is Color.RED
    assert session.vs_bot is False
    assert session.bot_depth == 6


def test_store_unknown_id_returns_none():
    assert SessionStore().get("no-such-id") is None


def test_store_ids_are_unique():
    store = SessionStore()
    ids = {store.create().id for _ in range(50)}
    assert len(ids) == 50
    assert len(store) == 50


# --- create game --------------------------------------------------------------


def test_create_game_defaults(client):
    data = client.post("/games", json={}).json()
    assert data["human_color"] == "black"
    assert data["vs_bot"] is True
    assert data["bot_depth"] == 4
    assert data["game"]["turn"] == "black"
    assert data["game"]["status"] == "ongoing"
    assert data["game"]["history"] == []
    assert data["id"]


def test_create_game_custom_options(client):
    data = client.post(
        "/games", json={"human_color": "red", "vs_bot": False, "bot_depth": 6}
    ).json()
    assert data["human_color"] == "red"
    assert data["vs_bot"] is False
    assert data["bot_depth"] == 6


def test_create_game_rejects_bad_input(client):
    assert client.post("/games", json={"human_color": "green"}).status_code == 422
    assert client.post("/games", json={"bot_depth": 0}).status_code == 422


# --- state and legal moves ----------------------------------------------------


def test_get_state_unknown_game_404(client):
    resp = client.get("/games/does-not-exist")
    assert resp.status_code == 404
    assert "detail" in resp.json()


def test_get_state(client):
    game_id = create_game(client)
    state = client.get(f"/games/{game_id}").json()
    assert state["game"]["board"][0] == ".b.b.b.b"
    assert state["game"]["board"][7] == "r.r.r.r."


def test_get_legal_moves_initial_position(client):
    game_id = create_game(client)
    resp = client.get(f"/games/{game_id}/moves")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["moves"]) == 7
    assert "b6-c5" in data["notations"]
    assert data["moves"][0] == {"start": data["moves"][0]["start"], "path": data["moves"][0]["path"], "captures": []}


# --- play a move --------------------------------------------------------------


def test_play_legal_move(client):
    game_id = create_game(client)
    move = {"start": "b6", "path": ["c5"], "captures": []}
    resp = client.post(f"/games/{game_id}/moves", json={"move": move})
    assert resp.status_code == 200
    data = resp.json()
    assert data["game"]["turn"] == "red"
    assert data["game"]["history"] == [{"start": "b6", "path": ["c5"], "captures": []}]
    # The piece actually moved on the board.
    assert data["game"]["board"][3][2] == "b"
    assert data["game"]["board"][2][1] == "."


def test_play_illegal_move_400_and_state_unchanged(client):
    game_id = create_game(client)
    move = {"start": "b6", "path": ["d4"], "captures": []}  # two squares, not a jump
    resp = client.post(f"/games/{game_id}/moves", json={"move": move})
    assert resp.status_code == 400
    assert "illegal" in resp.json()["detail"]
    assert client.get(f"/games/{game_id}").json()["game"]["turn"] == "black"


def test_play_malformed_move_400(client):
    game_id = create_game(client)
    resp = client.post(f"/games/{game_id}/moves", json={"move": {"start": "zz9"}})
    assert resp.status_code == 400
    assert "invalid move format" in resp.json()["detail"]


def test_play_move_unknown_game_404(client):
    move = {"start": "b6", "path": ["c5"], "captures": []}
    resp = client.post("/games/nope/moves", json={"move": move})
    assert resp.status_code == 404
    assert "detail" in resp.json()


def test_play_move_by_notation_string(client):
    game_id = create_game(client)
    resp = client.post(f"/games/{game_id}/moves", json={"notation": "b6-c5"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["game"]["turn"] == "red"
    assert data["game"]["history"] == [{"start": "b6", "path": ["c5"], "captures": []}]


def test_play_capture_by_notation_string():
    store = SessionStore()
    client = TestClient(create_app(store))
    session = store.create()
    session.game = Game(
        board=board_with(
            [(2, 3, Piece.man(Color.BLACK)), (3, 2, Piece.man(Color.RED))]
        ),
        turn=Color.BLACK,
    )
    resp = client.post(f"/games/{session.id}/moves", json={"notation": "d6xb4"})
    assert resp.status_code == 200
    assert resp.json()["game"]["status"] == "black_wins"
    assert resp.json()["game"]["history"][0]["captures"] == ["c5"]


def test_play_move_bad_notation_400(client):
    game_id = create_game(client)
    resp = client.post(f"/games/{game_id}/moves", json={"notation": "b6-d4"})
    assert resp.status_code == 400
    assert "invalid move notation" in resp.json()["detail"]


def test_play_move_requires_move_or_notation(client):
    game_id = create_game(client)
    resp = client.post(f"/games/{game_id}/moves", json={})
    assert resp.status_code == 400
    assert "provide" in resp.json()["detail"]


def test_mandatory_capture_enforced_through_api():
    store = SessionStore()
    client = TestClient(create_app(store))
    session = store.create()
    # Black man d4, red man c3: black must capture, a quiet move is illegal.
    session.game = Game(
        board=board_with(
            [(4, 3, Piece.man(Color.BLACK)), (5, 2, Piece.man(Color.RED))]
        ),
        turn=Color.BLACK,
    )
    game_id = session.id
    quiet = {"start": "d4", "path": ["e3"], "captures": []}
    resp = client.post(f"/games/{game_id}/moves", json={"move": quiet})
    assert resp.status_code == 400
    capture = {"start": "d4", "path": ["b2"], "captures": ["c3"]}
    resp = client.post(f"/games/{game_id}/moves", json={"move": capture})
    assert resp.status_code == 200
    state = resp.json()["game"]
    assert state["board"][5][2] == "."  # the red man on c3 is gone
    assert state["board"][6][1] == "b"


def test_play_after_game_over_409():
    store = SessionStore()
    client = TestClient(create_app(store))
    session = store.create()
    # Black captures red's last piece: d6xb4 over c5.
    session.game = Game(
        board=board_with(
            [(2, 3, Piece.man(Color.BLACK)), (3, 2, Piece.man(Color.RED))]
        ),
        turn=Color.BLACK,
    )
    game_id = session.id
    capture = {"start": "d6", "path": ["b4"], "captures": ["c5"]}
    resp = client.post(f"/games/{game_id}/moves", json={"move": capture})
    assert resp.status_code == 200
    assert resp.json()["game"]["status"] == "black_wins"
    quiet = {"start": "d6", "path": ["c5"], "captures": []}
    resp = client.post(f"/games/{game_id}/moves", json={"move": quiet})
    assert resp.status_code == 409
    assert "game is over" in resp.json()["detail"]


# --- bot endpoint -------------------------------------------------------------


def test_bot_move_when_bot_is_black(client):
    game_id = create_game(client, human_color="red", vs_bot=True, bot_depth=3)
    resp = client.post(f"/games/{game_id}/bot")
    assert resp.status_code == 200
    data = resp.json()
    assert data["bot_move"]["start"] in {"b6", "d6", "f6", "h6"}
    assert data["game"]["turn"] == "red"
    assert len(data["game"]["history"]) == 1
    # Not the bot's turn anymore.
    resp = client.post(f"/games/{game_id}/bot")
    assert resp.status_code == 400
    assert "not the bot's turn" in resp.json()["detail"]


def test_bot_move_errors(client):
    human_game = create_game(client, vs_bot=False)
    assert client.post(f"/games/{human_game}/bot").status_code == 400
    assert client.post("/games/nope/bot").status_code == 404


def test_full_flow_human_vs_bot(client):
    game_id = create_game(client, human_color="black", bot_depth=2)
    move = {"start": "b6", "path": ["c5"], "captures": []}
    assert client.post(f"/games/{game_id}/moves", json={"move": move}).status_code == 200
    resp = client.post(f"/games/{game_id}/bot")
    assert resp.status_code == 200
    state = client.get(f"/games/{game_id}").json()
    assert state["game"]["turn"] == "black"
    assert len(state["game"]["history"]) == 2
    # The bot's reply is a legal red move.
    notations = client.get(f"/games/{game_id}/moves").json()["notations"]
    assert len(notations) > 0


# --- analysis endpoints (preview + threats) -----------------------------------


def test_preview_move_is_read_only(client):
    game_id = create_game(client)
    resp = client.post(f"/games/{game_id}/preview", json={"notation": "b6-c5"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["notation"] == "b6-c5"
    assert data["turn"] == "red"
    assert data["captures"] == []
    assert data["opponent_captures"] == []
    assert data["safe"] is True
    assert len(data["board"]) == 8 and "board_text" in data
    # The game itself is untouched: nothing played, still black to move.
    state = client.get(f"/games/{game_id}").json()
    assert state["game"]["history"] == []
    assert state["game"]["turn"] == "black"


def test_preview_move_lists_opponent_replies():
    store = SessionStore()
    client = TestClient(create_app(store))
    session = store.create()
    # Black man d4, red man f2: after d4-e3, red can capture with f2xd4.
    session.game = Game(
        board=board_with(
            [(4, 3, Piece.man(Color.BLACK)), (6, 5, Piece.man(Color.RED))]
        ),
        turn=Color.BLACK,
    )
    resp = client.post(f"/games/{session.id}/preview", json={"notation": "d4-e3"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["opponent_captures"] == ["f2xd4"]
    assert data["opponent_capture_moves"] == [
        {"start": "f2", "path": ["d4"], "captures": ["e3"]}
    ]
    assert data["lost_pieces"] == ["e3"]
    assert data["safe"] is False
    assert client.get(f"/games/{session.id}").json()["game"]["history"] == []


def test_preview_move_errors(client):
    game_id = create_game(client)
    assert client.post("/games/nope/preview", json={"notation": "b6-c5"}).status_code == 404
    resp = client.post(f"/games/{game_id}/preview", json={"notation": "zz"})
    assert resp.status_code == 400
    assert "invalid move notation" in resp.json()["detail"]
    resp = client.post(f"/games/{game_id}/preview", json={"notation": "a3-b4"})
    assert resp.status_code == 400  # black to move
    assert "illegal move" in resp.json()["detail"]
    assert client.post(f"/games/{game_id}/preview", json={}).status_code == 422


def test_preview_move_after_game_over_409():
    store = SessionStore()
    client = TestClient(create_app(store))
    session = store.create()
    # Black captures red's last piece: d6xb4 over c5, game ends.
    session.game = Game(
        board=board_with(
            [(2, 3, Piece.man(Color.BLACK)), (3, 2, Piece.man(Color.RED))]
        ),
        turn=Color.BLACK,
    )
    game_id = session.id
    resp = client.post(f"/games/{game_id}/moves", json={"notation": "d6xb4"})
    assert resp.status_code == 200
    resp = client.post(f"/games/{game_id}/preview", json={"notation": "b6-c5"})
    assert resp.status_code == 409
    assert "game is over" in resp.json()["detail"]


def test_threats_initial_position(client):
    game_id = create_game(client)
    resp = client.get(f"/games/{game_id}/threats")
    assert resp.status_code == 200
    data = resp.json()
    assert data["turn"] == "black"
    assert data["hanging"] == []
    assert data["attackable"] == []
    assert len(data["board"]) == 8 and "board_text" in data
    # Read-only: state unchanged.
    assert client.get(f"/games/{game_id}").json()["game"]["history"] == []


def test_threats_with_hanging_and_attackable_pieces():
    store = SessionStore()
    client = TestClient(create_app(store))
    session = store.create()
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
    resp = client.get(f"/games/{session.id}/threats")
    assert resp.status_code == 200
    data = resp.json()
    assert data["attackable"] == [{"square": "c5", "moves": ["b6xd4"]}]
    assert data["hanging"][0]["square"] == "b6"
    assert set(data["hanging"][0]["attackers"]) == {"c5xa7", "a5xc7"}


def test_threats_unknown_game_404(client):
    resp = client.get("/games/nope/threats")
    assert resp.status_code == 404
    assert "detail" in resp.json()


# --- web UI static files ------------------------------------------------------


def test_web_ui_is_served_at_root(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "English Checkers" in resp.text
    assert client.get("/app.js").status_code == 200
    assert client.get("/style.css").status_code == 200
