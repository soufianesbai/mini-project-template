"""Rules: legal move generation, mandatory captures, multi-jumps, and kinging."""

from __future__ import annotations

from .board import DIRECTIONS, Board, in_bounds, square_name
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


def _chains_from(
    board: Board, color: Color, pos: Square, piece: Piece, base: Move
) -> list[Move]:
    """All maximal capture chains continuing `base`, with the moving piece at
    `pos`. `board` is the simulated position: the moving piece sits at `pos`
    and already-captured pieces are removed, so no piece can be jumped twice.
    A chain that can continue must be completed, so only maximal chains are
    returned."""
    chains: list[Move] = []
    for dr, dc in _directions(piece):
        mid: Square = (pos[0] + dr, pos[1] + dc)
        to: Square = (pos[0] + 2 * dr, pos[1] + 2 * dc)
        if not in_bounds(*to):
            continue
        jumped = board.get(*mid)
        if jumped is None or jumped.color is not color.opponent:
            continue
        if board.get(*to) is not None:
            continue
        chain = base.extended(to, mid)
        if not piece.is_king and to[0] == piece.color.king_row:
            # A man reaching the king row mid-jump is crowned and the turn ends
            # there: the chain does not continue (not even as a king).
            chains.append(chain)
            continue
        sim = board.copy()
        sim.remove(*pos)
        sim.remove(*mid)
        sim.set(*to, piece)
        further = _chains_from(sim, color, to, piece, chain)
        chains.extend(further if further else [chain])
    return chains


def captures(board: Board, color: Color) -> list[Move]:
    """All capture moves for `color` as full multi-jump chains (a jump that can
    continue must be completed)."""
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
            if jumped is None or jumped.color is not color.opponent:
                continue
            if board.get(*to) is not None:
                continue
            sim = board.copy()
            sim.remove(row, col)
            sim.remove(*mid)
            sim.set(*to, piece)
            first = Move.jump((row, col), to, mid)
            moves.extend(_chains_from(sim, color, to, piece, first) or [first])
    return moves


def legal_moves(board: Board, color: Color) -> list[Move]:
    """Legal moves for `color`. Captures are mandatory: if any capture is
    available, simple moves are not legal."""
    jumps = captures(board, color)
    return jumps if jumps else simple_moves(board, color)


def apply_move(board: Board, move: Move) -> Board:
    """Apply `move` to a copy of `board` and return the new board: the piece
    moves to `move.destination`, captured pieces are removed, and a man whose
    final square is the farthest row is crowned king."""
    new = board.copy()
    piece = new.remove(*move.start)
    if piece is None:
        raise ValueError(f"no piece to move at {square_name(*move.start)}")
    for captured in move.captures:
        new.remove(*captured)
    if not piece.is_king and move.destination[0] == piece.color.king_row:
        piece = piece.promoted()
    new.set(*move.destination, piece)
    return new
