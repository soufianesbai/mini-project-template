"""Export and replay game histories as JSON files.

`export_game` turns a Game (ongoing or finished) into a JSON-serializable
dict; `save_game`/`load_game` write and read that dict as a file. Loading
replays the moves from the initial position and checks they reproduce the
saved state, so a corrupted or hand-edited file is rejected. Games are
assumed to start from the standard setup (every game created through the
CLI, MCP server, or API does).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from .game import Game
from .moves import Move

EXPORT_FORMAT = "checkers-game"
EXPORT_VERSION = 1


def export_game(game: Game) -> dict:
    """JSON-serializable export of a game: format tag and version, the moves
    as notation strings, the result, and the full state (board, turn,
    status, draw clock, history)."""
    return {
        "format": EXPORT_FORMAT,
        "version": EXPORT_VERSION,
        "moves": [move.notation() for move in game.history],
        "result": game.status.value,
        "winner": game.winner.value if game.winner is not None else None,
        "state": game.to_dict(),
    }


def replay_moves(moves: Iterable[Move]) -> Game:
    """A fresh game from the initial position with `moves` played in order.
    Raises ValueError on the first illegal move or move after game over."""
    game = Game()
    for move in moves:
        game.play(move)
    return game


def parse_export(data: dict) -> Game:
    """Rebuild the Game from an export dict (export_game output). The moves
    are replayed from the initial position; if a state is embedded it must
    match the replayed game. Raises ValueError on bad input."""
    if not isinstance(data, dict) or data.get("format") != EXPORT_FORMAT:
        raise ValueError(f"not a {EXPORT_FORMAT} export (missing 'format' tag)")
    version = data.get("version")
    if version != EXPORT_VERSION:
        raise ValueError(f"unsupported export version: {version!r}")
    notations = data.get("moves")
    if not isinstance(notations, list) or any(not isinstance(n, str) for n in notations):
        raise ValueError("'moves' must be a list of notation strings")
    game = replay_moves(Move.parse(notation) for notation in notations)
    state = data.get("state")
    if state is not None and game.to_dict() != Game.from_dict(state).to_dict():
        raise ValueError("export is inconsistent: the moves do not reproduce the saved state")
    return game


def save_game(game: Game, path: str | Path) -> dict:
    """Export `game` and write it as JSON to `path`. Returns the export dict."""
    data = export_game(game)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
        fh.write("\n")
    return data


def load_game(path: str | Path) -> Game:
    """Load a game written by save_game(). Raises ValueError on a missing
    file, invalid JSON, or an invalid/inconsistent export."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        raise ValueError(f"no exported game at {path}") from None
    except json.JSONDecodeError as exc:
        raise ValueError(f"not a JSON file: {path} ({exc})") from exc
    return parse_export(data)
