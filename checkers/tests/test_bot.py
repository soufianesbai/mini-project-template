"""Bot tests: evaluation function, move legality, and basic strength sanity checks."""

from checkers.bot.evaluation import (
    ADVANCE_BONUS,
    BACK_ROW_BONUS,
    KING_VALUE,
    MAN_VALUE,
    MOBILITY_BONUS,
    evaluate,
)
from checkers.engine.board import Board
from checkers.engine.pieces import Color, Piece


def board_with(placements):
    """Build a board from (row, col, piece) placements."""
    board = Board()
    for row, col, piece in placements:
        board.set(row, col, piece)
    return board


def test_initial_board_is_balanced():
    board = Board.initial()
    assert evaluate(board, Color.BLACK) == 0.0
    assert evaluate(board, Color.RED) == 0.0


def test_evaluation_is_antisymmetric():
    board = board_with(
        [
            (2, 3, Piece.man(Color.BLACK)),
            (3, 4, Piece(Color.BLACK, is_king=True)),
            (5, 2, Piece.man(Color.RED)),
            (0, 7, Piece(Color.RED, is_king=True)),
        ]
    )
    assert evaluate(board, Color.BLACK) == -evaluate(board, Color.RED)


def test_king_worth_more_than_man():
    assert KING_VALUE > MAN_VALUE
    king_board = board_with([(3, 4, Piece(Color.BLACK, is_king=True))])
    man_board = board_with([(3, 4, Piece.man(Color.BLACK))])
    assert evaluate(king_board, Color.BLACK) > evaluate(man_board, Color.BLACK)


def test_advancement_bonus():
    near = board_with([(5, 2, Piece.man(Color.BLACK))])
    far = board_with([(2, 5, Piece.man(Color.BLACK))])
    # Same mobility (2 moves each); the man on row 5 is 3 rows further advanced.
    assert evaluate(near, Color.BLACK) - evaluate(far, Color.BLACK) == 3 * ADVANCE_BONUS


def test_back_row_bonus():
    back = board_with([(0, 3, Piece.man(Color.BLACK))])  # black's back row
    forward = board_with([(1, 2, Piece.man(Color.BLACK))])
    # Same mobility (2 moves each); row 0 has the back-row bonus but one less advance.
    assert (
        evaluate(back, Color.BLACK) - evaluate(forward, Color.BLACK)
        == BACK_ROW_BONUS - ADVANCE_BONUS
    )


def test_mobility_bonus():
    # Same material (one king each); only the number of legal moves differs.
    mobile = board_with(
        [(3, 4, Piece(Color.BLACK, is_king=True)), (0, 1, Piece(Color.RED, is_king=True))]
    )
    cornered = board_with(
        [(0, 1, Piece(Color.BLACK, is_king=True)), (3, 4, Piece(Color.RED, is_king=True))]
    )
    # Center king has 4 moves vs corner king's 2: mobility +2 vs -2.
    assert evaluate(mobile, Color.BLACK) - evaluate(cornered, Color.BLACK) == 4 * MOBILITY_BONUS


def test_extra_piece_is_advantage():
    board = board_with([(4, 3, Piece.man(Color.BLACK))])
    assert evaluate(board, Color.BLACK) > 0
    assert evaluate(board, Color.RED) < 0
