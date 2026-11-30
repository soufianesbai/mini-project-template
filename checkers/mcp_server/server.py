"""MCP server wrapping the engine and bot as agent-callable tools (stdio transport).

Tools: new_game, get_state (includes a text drawing of the board), legal_moves,
play_move (notation like 'c3-d4' or 'c3xe5xg7'), bot_move, plus the read-only
analysis tools preview_move (what happens after a move, including the
opponent's capture replies) and threats (hanging/attackable pieces), plus
export_game to save a game's history as JSON. Games live in the same
in-memory SessionStore the HTTP API uses — no duplicated logic.

Run directly with `uv run checkers-mcp` (or `uv run python -m checkers.mcp_server.server`).
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from ..api.sessions import DEFAULT_BOT_DEPTH, Session, SessionStore, session_view
from ..bot.search import best_move
from ..engine import analysis, history
from ..engine.board import render_board
from ..engine.game import GameStatus
from ..engine.moves import Move
from ..engine.pieces import Color

store = SessionStore()

mcp = FastMCP("checkers")


def _require_session(game_id: str) -> Session:
    session = store.get(game_id)
    if session is None:
        raise ValueError(f"unknown game id: {game_id}")
    return session


def _view(session: Session) -> dict:
    view = session_view(session)
    view["board_text"] = render_board(session.game.board)
    return view


@mcp.tool()
def new_game(color: str = "black", vs_bot: bool = True, bot_depth: int = DEFAULT_BOT_DEPTH) -> dict:
    """Start a new English draughts game; returns the game id and state.

    Args:
        color: the color the caller plays, 'black' or 'red' (black moves first).
        vs_bot: if true, the opponent is the built-in bot.
        bot_depth: bot search depth in plies, 1-10.
    """
    try:
        human_color = Color(color)
    except ValueError:
        raise ValueError(f"color must be 'black' or 'red', got {color!r}") from None
    if not 1 <= bot_depth <= 10:
        raise ValueError(f"bot_depth must be between 1 and 10, got {bot_depth}")
    session = store.create(human_color=human_color, vs_bot=vs_bot, bot_depth=bot_depth)
    return _view(session)


@mcp.tool()
def get_state(game_id: str) -> dict:
    """Get a game's state: settings, board rows, a text drawing of the board,
    whose turn it is, status, and move history."""
    return _view(_require_session(game_id))


@mcp.tool()
def legal_moves(game_id: str) -> dict:
    """List the legal moves for the side to move as notation strings:
    'c3-d4' quiet, 'c3xe5' capture, 'c3xe5xg7' multi-jump."""
    session = _require_session(game_id)
    moves = session.game.legal_moves()
    return {
        "turn": session.game.turn.value,
        "notations": [m.notation() for m in moves],
        "moves": [m.to_dict() for m in moves],
    }


@mcp.tool()
def play_move(game_id: str, notation: str) -> dict:
    """Play a move given in algebraic notation, e.g. 'c3-d4' or 'c3xe5xg7'.
    Returns the updated state including a text drawing of the board."""
    session = _require_session(game_id)
    game = session.game
    if game.status is not GameStatus.ONGOING:
        raise ValueError(f"game is over ({game.status.value})")
    move = Move.parse(notation)
    game.play(move)
    return _view(session)


@mcp.tool()
def bot_move(game_id: str) -> dict:
    """Make the bot play its turn (only in games created with vs_bot=true).
    Returns the updated state and the bot's move as a notation string."""
    session = _require_session(game_id)
    if not session.vs_bot:
        raise ValueError("this game is not against the bot")
    game = session.game
    if game.status is not GameStatus.ONGOING:
        raise ValueError(f"game is over ({game.status.value})")
    if game.turn is session.human_color:
        raise ValueError("it is not the bot's turn")
    move = best_move(game, depth=session.bot_depth)
    if move is None:
        raise ValueError("bot has no legal move")
    game.play(move)
    view = _view(session)
    view["bot_move"] = move.notation()
    return view


@mcp.tool()
def preview_move(game_id: str, notation: str) -> dict:
    """Preview a move without playing it: the position after the move (board
    rows + text drawing) and all captures the opponent could make in reply,
    as notations and full moves — multi-jumps included — plus which of your
    pieces those replies would capture ('lost_pieces') and 'safe' (true when
    the opponent has no capture in reply). Does not change the game.
    Raises ValueError on unknown game id, finished game, or illegal notation."""
    session = _require_session(game_id)
    return analysis.preview_move(session.game, Move.parse(notation))


@mcp.tool()
def threats(game_id: str) -> dict:
    """Threat analysis for the side to move: 'hanging' lists your pieces the
    opponent could capture right now (each with the attacking move notations),
    'attackable' lists enemy pieces you could capture right now (each with your
    capturing move notations). Includes the current board as text."""
    session = _require_session(game_id)
    return analysis.threats(session.game)


@mcp.tool()
def export_game(game_id: str, path: str | None = None) -> dict:
    """Export a game (ongoing or finished) as a JSON-serializable dict: format
    tag and version, the moves as notation strings, the result, and the full
    game state. With `path`, the export is also written to that JSON file —
    load it back with checkers.engine.history.load_game() or the CLI's
    'replay' command."""
    session = _require_session(game_id)
    if path:
        return history.save_game(session.game, path)
    return history.export_game(session.game)


def main() -> None:
    """Run the MCP server on stdio."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
