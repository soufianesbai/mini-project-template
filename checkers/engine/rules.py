"""Rules: legal move generation, mandatory captures, multi-jumps, and kinging."""

from __future__ import annotations

from .board import DIRECTIONS, Board, in_bounds
from .moves import Move, Square
from .pieces import Color, Piece


def _directions(piece: Piece) -> tuple[Square, ...]:
    """Movement/capture directions: men go diagonally forward only (English
    draughts), kings in all four diagonal directions."""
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


def captures(board: Board, color: Color) -> list[Move]:
    """All single jumps for `color`: over an adjacent enemy piece to the empty
    square immediately beyond it. Men jump forward only. Multi-jump chaining
    is layered on in a later step, so each returned Move is exactly one jump."""
    moves: list[Move] = []
    for row, col, piece in board.pieces():
        if piece.color is not color:
            continue
        for dr, dc in _directions(piece):
            mid: Square = (row + dr, col + dc)
            to: Square = (row + 2 * dr, col + 2 * dc)
            if not in_bounds(*to):
                continue
            jumped = board.get(*mid)
            if (
                jumped is not None
                and jumped.color is color.opponent
                and board.get(*to) is None
            ):
                moves.append(Move.jump((row, col), to, mid))
    return moves


def legal_moves(board: Board, color: Color) -> list[Move]:
    """Legal moves for `color`. Captures are mandatory: if any capture is
    available, simple moves are not legal."""
    jumps = captures(board, color)
    return jumps if jumps else simple_moves(board, color)
