"""In-memory game session store keyed by game id."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from ..engine.game import Game
from ..engine.pieces import Color

DEFAULT_BOT_DEPTH = 4


@dataclass
class Session:
    """One game plus how it is played: the human's color and the bot settings."""

    game: Game
    human_color: Color = Color.BLACK
    vs_bot: bool = True
    bot_depth: int = DEFAULT_BOT_DEPTH
    id: str = field(default_factory=lambda: uuid.uuid4().hex)


class SessionStore:
    """Keeps game sessions in memory, keyed by session id."""

    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}

    def create(
        self,
        human_color: Color = Color.BLACK,
        vs_bot: bool = True,
        bot_depth: int = DEFAULT_BOT_DEPTH,
    ) -> Session:
        """Create a new game session, store it, and return it (its id is the key)."""
        session = Session(
            game=Game(), human_color=human_color, vs_bot=vs_bot, bot_depth=bot_depth
        )
        self._sessions[session.id] = session
        return session

    def get(self, session_id: str) -> Session | None:
        """The session with this id, or None if the id is unknown."""
        return self._sessions.get(session_id)

    def __len__(self) -> int:
        return len(self._sessions)


def session_view(session: Session) -> dict:
    """Full JSON view of a session: settings plus the game state.
    Shared by the HTTP API, the MCP server, and the CLI's saved files."""
    return {
        "id": session.id,
        "human_color": session.human_color.value,
        "vs_bot": session.vs_bot,
        "bot_depth": session.bot_depth,
        "game": session.game.to_dict(),
    }


def session_from_dict(data: dict) -> Session:
    """Rebuild a Session from session_view() output (e.g. a CLI-saved JSON file)."""
    return Session(
        game=Game.from_dict(data["game"]),
        human_color=Color(data["human_color"]),
        vs_bot=bool(data["vs_bot"]),
        bot_depth=int(data["bot_depth"]),
        id=str(data.get("id") or uuid.uuid4().hex),
    )
