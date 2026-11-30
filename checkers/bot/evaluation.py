"""Static board evaluation function used by the bot's search.

The score is from one color's perspective: positive means that color is
better. Terms: material (kings worth more than men), advancement of men
toward the king row, a bonus for men holding their own back row (they guard
against the opponent being crowned), and mobility (legal-move count).
"""

from __future__ import annotations

from ..engine import rules
from ..engine.board import SIZE, Board
from ..engine.pieces import Color

MAN_VALUE = 100.0
KING_VALUE = 300.0  # a king is worth three men
ADVANCE_BONUS = 5.0  # per row a man has advanced toward the king row
BACK_ROW_BONUS = 10.0  # for a man on its own back row
MOBILITY_BONUS = 2.0  # per legal move more than the opponent has


def evaluate(board: Board, color: Color) -> float:
    """Static evaluation of `board` from `color`'s perspective."""
    score = 0.0
    for row, _col, piece in board.pieces():
        sign = 1.0 if piece.color is color else -1.0
        if piece.is_king:
            score += sign * KING_VALUE
            continue
        value = MAN_VALUE
        # Advancement: 0 on the man's starting row, SIZE - 1 on the king row.
        advance = (SIZE - 1) - abs(piece.color.king_row - row)
        value += ADVANCE_BONUS * advance
        # Back row: the row opposite the king row, where the man started.
        if row == SIZE - 1 - piece.color.king_row:
            value += BACK_ROW_BONUS
        score += sign * value
    mobility = len(rules.legal_moves(board, color)) - len(
        rules.legal_moves(board, color.opponent)
    )
    score += MOBILITY_BONUS * mobility
    return score
