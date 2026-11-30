"""Tests for move generation: simple moves, captures, multi-jumps, kinging."""

import pytest

from checkers.engine.board import Board
from checkers.engine.moves import Move
from checkers.engine.pieces import Color, Piece
from checkers.engine.rules import apply_move, captures, legal_moves, simple_moves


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


# --- single captures --------------------------------------------------------


def test_no_captures_on_initial_board():
    board = Board.initial()
    assert captures(board, Color.BLACK) == []
    assert captures(board, Color.RED) == []


def test_black_man_captures_forward():
    board = board_with(
        [(4, 3, Piece.man(Color.BLACK)), (5, 2, Piece.man(Color.RED))]
    )
    moves = captures(board, Color.BLACK)
    assert len(moves) == 1
    move = moves[0]
    assert move.is_capture
    assert move.start == (4, 3)
    assert move.destination == (6, 1)
    assert move.captures == ((5, 2),)
    assert move.notation() == "d4xb2"


def test_black_man_does_not_capture_backward():
    # The red piece is behind the black man (row 3 < row 4): men capture forward only.
    board = board_with(
        [(4, 3, Piece.man(Color.BLACK)), (3, 2, Piece.man(Color.RED))]
    )
    assert captures(board, Color.BLACK) == []


def test_red_man_captures_forward_not_backward():
    # Forward for red is -1 row: the black piece on row 2 is capturable...
    board = board_with(
        [(3, 4, Piece.man(Color.RED)), (2, 3, Piece.man(Color.BLACK))]
    )
    moves = captures(board, Color.RED)
    assert [(m.destination, m.captures) for m in moves] == [((1, 2), ((2, 3),))]
    # ...but the one behind it (row 4) is not.
    board = board_with(
        [(3, 4, Piece.man(Color.RED)), (4, 3, Piece.man(Color.BLACK))]
    )
    assert captures(board, Color.RED) == []


def test_capture_requires_empty_landing_square():
    board = board_with(
        [
            (4, 3, Piece.man(Color.BLACK)),
            (5, 2, Piece.man(Color.RED)),
            (6, 1, Piece.man(Color.BLACK)),  # landing square occupied
        ]
    )
    assert captures(board, Color.BLACK) == []


def test_capture_requires_enemy_piece_in_middle():
    board = board_with(
        [(4, 3, Piece.man(Color.BLACK)), (5, 2, Piece.man(Color.BLACK))]
    )
    assert captures(board, Color.BLACK) == []


def test_capture_blocked_at_board_edge():
    # Jump off the board is impossible: (0, 1) -> over (1, 0) -> col -1.
    board = board_with(
        [(0, 1, Piece.man(Color.BLACK)), (1, 0, Piece.man(Color.RED))]
    )
    assert captures(board, Color.BLACK) == []


# --- mandatory capture rule -------------------------------------------------


def test_mandatory_capture_hides_simple_moves():
    board = board_with(
        [
            (4, 3, Piece.man(Color.BLACK)),
            (5, 2, Piece.man(Color.RED)),  # capturable by the man on (4, 3)
            (2, 7, Piece.man(Color.BLACK)),  # has a simple move to (3, 6)
        ]
    )
    legal = legal_moves(board, Color.BLACK)
    assert len(legal) == 1
    assert legal[0].is_capture
    assert legal[0].start == (4, 3)
    assert legal[0].destination == (6, 1)


def test_legal_moves_fall_back_to_simple_moves_without_captures():
    board = Board.initial()
    assert legal_moves(board, Color.BLACK) == simple_moves(board, Color.BLACK)
    assert all(not m.is_capture for m in legal_moves(board, Color.BLACK))


# --- multi-jumps ------------------------------------------------------------


def test_double_jump_is_a_single_chain():
    board = board_with(
        [
            (2, 5, Piece.man(Color.BLACK)),
            (3, 4, Piece.man(Color.RED)),
            (5, 2, Piece.man(Color.RED)),
        ]
    )
    moves = captures(board, Color.BLACK)
    assert len(moves) == 1
    move = moves[0]
    assert move.start == (2, 5)
    assert move.destination == (6, 1)
    assert move.captures == ((3, 4), (5, 2))
    assert move.notation() == "f6xd4xb2"


def test_triple_jump_chain():
    board = board_with(
        [
            (0, 7, Piece.man(Color.BLACK)),
            (1, 6, Piece.man(Color.RED)),
            (3, 4, Piece.man(Color.RED)),
            (5, 2, Piece.man(Color.RED)),
        ]
    )
    moves = captures(board, Color.BLACK)
    assert len(moves) == 1
    assert moves[0].captures == ((1, 6), (3, 4), (5, 2))
    assert moves[0].notation() == "h8xf6xd4xb2"


def test_legal_moves_returns_full_chain_not_partial():
    board = board_with(
        [
            (2, 5, Piece.man(Color.BLACK)),
            (3, 4, Piece.man(Color.RED)),
            (5, 2, Piece.man(Color.RED)),
            (0, 1, Piece.man(Color.BLACK)),  # also has simple moves
        ]
    )
    legal = legal_moves(board, Color.BLACK)
    assert len(legal) == 1
    assert legal[0].is_capture
    assert len(legal[0].captures) == 2  # chain completed, not stopped early


def test_player_may_choose_between_different_captures():
    board = board_with(
        [
            (2, 3, Piece.man(Color.BLACK)),
            (3, 2, Piece.man(Color.RED)),
            (3, 4, Piece.man(Color.BLACK)),
            (4, 3, Piece.man(Color.RED)),
        ]
    )
    legal = legal_moves(board, Color.BLACK)
    assert len(legal) == 2
    assert all(len(m.captures) == 1 for m in legal)
    assert move_set(legal) == {((2, 3), (4, 1)), ((3, 4), (5, 2))}


# --- kinging ----------------------------------------------------------------


def test_man_is_crowned_on_king_row_simple_move():
    board = board_with([(6, 1, Piece.man(Color.BLACK))])
    new = apply_move(board, Move.quiet((6, 1), (7, 0)))
    assert new.get(7, 0) == Piece(Color.BLACK, is_king=True)
    assert new.get(6, 1) is None
    # The original board is untouched.
    assert board.get(6, 1) == Piece.man(Color.BLACK)


def test_red_man_is_crowned_on_row_0():
    board = board_with([(1, 2, Piece.man(Color.RED))])
    new = apply_move(board, Move.quiet((1, 2), (0, 1)))
    assert new.get(0, 1) == Piece(Color.RED, is_king=True)


def test_man_not_on_king_row_stays_man():
    board = board_with([(4, 3, Piece.man(Color.BLACK))])
    new = apply_move(board, Move.quiet((4, 3), (5, 2)))
    assert new.get(5, 2) == Piece.man(Color.BLACK)


def test_multi_jump_ending_on_king_row_promotes_and_stops():
    board = board_with(
        [
            (3, 2, Piece.man(Color.BLACK)),
            (4, 1, Piece.man(Color.RED)),
            (6, 1, Piece.man(Color.RED)),
        ]
    )
    moves = captures(board, Color.BLACK)
    assert len(moves) == 1
    move = moves[0]
    assert move.destination == (7, 2)  # king row: the chain ends there
    assert move.captures == ((4, 1), (6, 1))
    assert move.notation() == "c5xa3xc1"
    new = apply_move(board, move)
    assert new.get(7, 2) == Piece(Color.BLACK, is_king=True)
    assert new.get(4, 1) is None and new.get(6, 1) is None


def test_apply_move_removes_captured_pieces():
    board = board_with(
        [
            (2, 5, Piece.man(Color.BLACK)),
            (3, 4, Piece.man(Color.RED)),
            (5, 2, Piece.man(Color.RED)),
        ]
    )
    move = captures(board, Color.BLACK)[0]
    new = apply_move(board, move)
    assert new.get(3, 4) is None and new.get(5, 2) is None
    assert new.get(6, 1) == Piece.man(Color.BLACK)


def test_king_stays_king_after_move():
    king = Piece(Color.BLACK, is_king=True)
    board = board_with([(4, 3, king)])
    new = apply_move(board, Move.quiet((4, 3), (5, 2)))
    assert new.get(5, 2) == king


def test_apply_move_requires_piece_at_start():
    with pytest.raises(ValueError):
        apply_move(Board(), Move.quiet((4, 3), (5, 2)))


# --- kings move and capture in all four directions ---------------------------


def test_king_simple_moves_all_four_directions():
    board = board_with([(3, 4, Piece(Color.BLACK, is_king=True))])
    assert move_set(simple_moves(board, Color.BLACK)) == {
        ((3, 4), (2, 3)),
        ((3, 4), (2, 5)),
        ((3, 4), (4, 3)),
        ((3, 4), (4, 5)),
    }


def test_king_at_corner_has_two_moves():
    board = board_with([(0, 1, Piece(Color.BLACK, is_king=True))])
    assert move_set(simple_moves(board, Color.BLACK)) == {
        ((0, 1), (1, 0)),
        ((0, 1), (1, 2)),
    }


def test_king_captures_in_all_four_directions():
    board = board_with(
        [
            (3, 4, Piece(Color.BLACK, is_king=True)),
            (2, 3, Piece.man(Color.RED)),
            (2, 5, Piece.man(Color.RED)),
            (4, 3, Piece.man(Color.RED)),
            (4, 5, Piece.man(Color.RED)),
        ]
    )
    moves = captures(board, Color.BLACK)
    assert move_set(moves) == {
        ((3, 4), (1, 2)),
        ((3, 4), (1, 6)),
        ((3, 4), (5, 2)),
        ((3, 4), (5, 6)),
    }
    assert all(len(m.captures) == 1 for m in moves)


def test_king_captures_backward_but_man_does_not():
    # For black, "backward" is up: a king jumps over (2, 3) landing on (1, 2)...
    board = board_with(
        [(3, 4, Piece(Color.BLACK, is_king=True)), (2, 3, Piece.man(Color.RED))]
    )
    assert move_set(captures(board, Color.BLACK)) == {((3, 4), (1, 2))}
    # ...while a man in the same spot has no capture (men capture forward only).
    board_man = board_with(
        [(3, 4, Piece.man(Color.BLACK)), (2, 3, Piece.man(Color.RED))]
    )
    assert captures(board_man, Color.BLACK) == []


def test_king_multi_jump():
    board = board_with(
        [
            (2, 3, Piece(Color.BLACK, is_king=True)),
            (3, 2, Piece.man(Color.RED)),
            (5, 2, Piece.man(Color.RED)),
        ]
    )
    moves = captures(board, Color.BLACK)
    assert len(moves) == 1
    assert moves[0].captures == ((3, 2), (5, 2))
    assert moves[0].notation() == "d6xb4xd2"


def test_captured_piece_cannot_be_jumped_twice():
    board = board_with(
        [(2, 3, Piece(Color.BLACK, is_king=True)), (3, 2, Piece.man(Color.RED))]
    )
    moves = captures(board, Color.BLACK)
    # Only chain: (2,3)x(4,1). From (4,1) the piece on (3,2) is already captured,
    # so no second jump over it exists.
    assert len(moves) == 1
    assert moves[0].captures == ((3, 2),)


def test_mandatory_capture_applies_to_kings():
    board = board_with(
        [
            (3, 4, Piece(Color.BLACK, is_king=True)),
            (4, 5, Piece.man(Color.RED)),
            (0, 1, Piece(Color.BLACK, is_king=True)),  # has simple moves too
        ]
    )
    legal = legal_moves(board, Color.BLACK)
    assert len(legal) == 1
    assert legal[0].is_capture
    assert legal[0].start == (3, 4)
