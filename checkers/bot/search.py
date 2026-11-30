"""Minimax search with alpha-beta pruning over engine move generation.

The search is from the root side's perspective; terminal positions score
±WIN_SCORE (larger for faster wins / smaller for slower losses), draws score 0.
"""

from __future__ import annotations

import math

from ..engine.game import Game, GameStatus
from ..engine.moves import Move
from ..engine.pieces import Color
from .evaluation import evaluate

WIN_SCORE = 100_000.0
DEFAULT_DEPTH = 4


def best_move(game: Game, depth: int = DEFAULT_DEPTH) -> Move | None:
    """The best move for the side to move in `game`, searched `depth` plies deep
    with alpha-beta pruning. Returns None if there is no legal move."""
    if depth < 1:
        raise ValueError("depth must be >= 1")
    root = game.turn
    best: Move | None = None
    best_score = -math.inf
    alpha = -math.inf
    for move in game.legal_moves():
        score = _negamax(_child(game, move), depth - 1, alpha, math.inf, root)
        if score > best_score:
            best_score = score
            best = move
        alpha = max(alpha, score)
    return best


def _child(game: Game, move: Move) -> Game:
    """A copy of `game` with `move` played (turn and status updated)."""
    child = Game(
        board=game.board.copy(),
        turn=game.turn,
        history=list(game.history),
        status=game.status,
        halfmove_clock=game.halfmove_clock,
    )
    child.play(move)
    return child


def _negamax(game: Game, depth: int, alpha: float, beta: float, root: Color) -> float:
    """Best score for `root` from this position, searching `depth` plies deep."""
    if game.status is not GameStatus.ONGOING:
        if game.status is GameStatus.DRAW:
            return 0.0
        return WIN_SCORE + depth if game.winner is root else -(WIN_SCORE + depth)
    if depth == 0:
        return evaluate(game.board, root)
    if game.turn is root:
        value = -math.inf
        for move in game.legal_moves():
            value = max(value, _negamax(_child(game, move), depth - 1, alpha, beta, root))
            alpha = max(alpha, value)
            if alpha >= beta:
                break
        return value
    value = math.inf
    for move in game.legal_moves():
        value = min(value, _negamax(_child(game, move), depth - 1, alpha, beta, root))
        beta = min(beta, value)
        if alpha >= beta:
            break
    return value
