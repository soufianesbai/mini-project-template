"""Tests for move generation: simple moves, captures, mandatory captures."""

from checkers.engine.board import Board
from checkers.engine.pieces import Color, Piece
from checkers.engine.rules import legal_moves, simple_moves


def board_with(placements):
    """Build a board from (row, col, piece) placements."""
    board = Board()
    for row, col, piece in placements:
        board.set(row, col, piece)
    return board


def move_set(moves):
    """Set of (start, destination) pairs for comparison."""
    return {(m.start, m.destination) for m in moves}


# --- simple moves -----------------------------------------------------------


def test_initial_board_has_7_simple_moves_per_side():
    board = Board.initial()
    assert len(simple_moves(board, Color.BLACK)) == 7
    assert len(simple_moves(board, Color.RED)) == 7


def test_black_men_move_one_square_forward():
    board = board_with([(4, 3, Piece.man(Color.BLACK))])
    moves = simple_moves(board, Color.BLACK)
    assert move_set(moves) == {((4, 3), (5, 2)), ((4, 3), (5, 4))}
    for move in moves:
        assert not move.is_capture
        assert move.destination[0] == 5  # forward for black is +1 row


def test_red_men_move_one_square_forward():
    board = board_with([(3, 2, Piece.man(Color.RED))])
    # forward for red is -1 row; no backward or sideways moves
    assert move_set(simple_moves(board, Color.RED)) == {((3, 2), (2, 1)), ((3, 2), (2, 3))}


def test_simple_move_blocked_by_occupied_square():
    board = board_with(
        [(4, 3, Piece.man(Color.BLACK)), (5, 2, Piece.man(Color.RED))]
    )
    assert move_set(simple_moves(board, Color.BLACK)) == {((4, 3), (5, 4))}


def test_simple_move_blocked_at_board_edge():
    board = board_with([(2, 7, Piece.man(Color.BLACK))])  # h6, col 8 is off-board
    assert move_set(simple_moves(board, Color.BLACK)) == {((2, 7), (3, 6))}


def test_no_simple_moves_for_side_without_pieces():
    board = board_with([(4, 3, Piece.man(Color.BLACK))])
    assert simple_moves(board, Color.RED) == []


def test_legal_moves_are_simple_moves_for_now():
    board = Board.initial()
    assert legal_moves(board, Color.BLACK) == simple_moves(board, Color.BLACK)
