"""REST-ish JSON endpoints: new game, get state, legal moves, play move, bot move,
plus read-only analysis (move preview, threats) from the engine analysis module.

Errors are clean JSON via HTTPException: 404 for unknown game ids, 400 for
malformed or illegal moves, 409 when the game is over, 422 for bad request bodies.
"""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..bot.search import best_move
from ..engine import analysis
from ..engine.game import GameStatus
from ..engine.moves import Move
from ..engine.pieces import Color
from .sessions import DEFAULT_BOT_DEPTH, Session, SessionStore, session_view


class CreateGameRequest(BaseModel):
    """Options for a new game: which color the human plays, and bot settings."""

    human_color: Literal["black", "red"] = "black"
    vs_bot: bool = True
    bot_depth: int = Field(default=DEFAULT_BOT_DEPTH, ge=1, le=10)


class PlayMoveRequest(BaseModel):
    """A move either as a Move.to_dict() JSON object ({"start": "b6", ...}) or as
    a plain notation string like 'b6-c5' (quiet) or 'd6xb4' (capture)."""

    move: dict[str, Any] | None = None
    notation: str | None = None


class PreviewMoveRequest(BaseModel):
    """A move to preview without playing it, as a notation string like
    'b6-c5' (quiet) or 'd6xb4' (capture)."""

    notation: str


def _get_session(store: SessionStore, game_id: str) -> Session:
    session = store.get(game_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"unknown game id: {game_id}")
    return session


def create_router(store: SessionStore) -> APIRouter:
    """Build the API router bound to the given session store."""
    router = APIRouter()

    @router.post("/games", status_code=201)
    def create_game(request: CreateGameRequest) -> dict:
        session = store.create(
            human_color=Color(request.human_color),
            vs_bot=request.vs_bot,
            bot_depth=request.bot_depth,
        )
        return session_view(session)

    @router.get("/games/{game_id}")
    def get_state(game_id: str) -> dict:
        return session_view(_get_session(store, game_id))

    @router.get("/games/{game_id}/moves")
    def get_legal_moves(game_id: str) -> dict:
        moves = _get_session(store, game_id).game.legal_moves()
        return {
            "moves": [m.to_dict() for m in moves],
            "notations": [m.notation() for m in moves],
        }

    @router.post("/games/{game_id}/moves")
    def play_move(game_id: str, request: PlayMoveRequest) -> dict:
        session = _get_session(store, game_id)
        game = session.game
        if game.status is not GameStatus.ONGOING:
            raise HTTPException(
                status_code=409, detail=f"game is over ({game.status.value})"
            )
        if request.notation is not None:
            try:
                move = Move.parse(request.notation)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        elif request.move is not None:
            try:
                move = Move.from_dict(request.move)
            except (KeyError, TypeError, ValueError) as exc:
                raise HTTPException(
                    status_code=400, detail=f"invalid move format: {exc}"
                ) from exc
        else:
            raise HTTPException(status_code=400, detail="provide 'move' or 'notation'")
        try:
            game.play(move)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return session_view(session)

    @router.post("/games/{game_id}/bot")
    def play_bot_move(game_id: str) -> dict:
        session = _get_session(store, game_id)
        game = session.game
        if not session.vs_bot:
            raise HTTPException(status_code=400, detail="this game is not against the bot")
        if game.status is not GameStatus.ONGOING:
            raise HTTPException(
                status_code=409, detail=f"game is over ({game.status.value})"
            )
        if game.turn is session.human_color:
            raise HTTPException(status_code=400, detail="it is not the bot's turn")
        move = best_move(game, depth=session.bot_depth)
        if move is None:
            raise HTTPException(status_code=409, detail="bot has no legal move")
        game.play(move)
        return {**session_view(session), "bot_move": move.to_dict()}

    @router.post("/games/{game_id}/preview")
    def preview_move(game_id: str, request: PreviewMoveRequest) -> dict:
        """Simulate a move without playing it: the position after the move and
        every capture the opponent could make in reply. Read-only."""
        session = _get_session(store, game_id)
        game = session.game
        if game.status is not GameStatus.ONGOING:
            raise HTTPException(
                status_code=409, detail=f"game is over ({game.status.value})"
            )
        try:
            move = Move.parse(request.notation)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        try:
            return analysis.preview_move(game, move)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/games/{game_id}/threats")
    def get_threats(game_id: str) -> dict:
        """Threat analysis of the current position for the side to move:
        hanging pieces and attackable enemy pieces. Read-only."""
        return analysis.threats(_get_session(store, game_id).game)

    return router
