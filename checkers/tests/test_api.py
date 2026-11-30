"""API endpoint tests plus rules-integration tests through the HTTP layer."""

from checkers.api.sessions import SessionStore
from checkers.engine.game import GameStatus
from checkers.engine.pieces import Color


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
