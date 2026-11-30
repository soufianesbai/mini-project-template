"""Rules: legal move generation, mandatory captures, multi-jumps, and kinging."""

from __future__ import annotations

from .board import DIRECTIONS, Board, in_bounds
from .moves import Move, Square
from .pieces import Color, Piece


def _directions(piece: Piece) -> tuple[Square, ...]:
    """Movement directions: men go diagonally forward only (English draughts),
    kings in all four diagonal directions."""
    if piece.is_king:
        return DIRECTIONS
    forward = piece.color.forward
    return ((forward, -1), (forward, 1))


def simple_moves(board: Board, color: Color) -> list[Move]:
    """All one-square diagonal moves for `color` onto empty squares."""
    moves: list[Move] = []
    for row, col, piece in board.pieces():
        if piece.color is not color:
            continue
        for dr, dc in _directions(piece):
            to: Square = (row + dr, col + dc)
            if in_bounds(*to) and board.get(*to) is None:
                moves.append(Move.quiet((row, col), to))
    return moves


def legal_moves(board: Board, color: Color) -> list[Move]:
    """Legal moves for `color`. (Mandatory-capture rule is added in the next step.)"""
    return simple_moves(board, color)
