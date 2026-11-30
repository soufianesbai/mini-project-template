"""Tests for the board representation: initial setup and dark-square coordinate helpers."""

import pytest

from checkers.engine.board import (
    SIZE,
    Board,
    dark_squares,
    in_bounds,
    is_dark_square,
    parse_square,
    render_board,
    square_name,
)
from checkers.engine.pieces import Color, Piece


def test_initial_setup_has_12_pieces_each():
    board = Board.initial()
    assert board.count(Color.RED) == 12
    assert board.count(Color.BLACK) == 12
    assert len(list(board.pieces())) == 24


def test_initial_setup_rows():
    board = Board.initial()
    for row, col, piece in board.pieces():
        if piece.color is Color.BLACK:
            assert 0 <= row <= 2
            assert not piece.is_king
        else:
            assert 5 <= row <= 7
            assert not piece.is_king
    # The middle rows are empty.
    for row in (3, 4):
        for col in range(SIZE):
            assert board.get(row, col) is None


def test_initial_setup_uses_dark_squares_only():
    board = Board.initial()
    for row, col, _ in board.pieces():
        assert is_dark_square(row, col)


def test_dark_squares_count_and_corners():
    assert len(dark_squares()) == 32
    assert is_dark_square(7, 0)  # a1 is dark
    assert is_dark_square(0, 7)  # h8 is dark
    assert not is_dark_square(0, 0)  # a8 is light
    assert not is_dark_square(7, 7)  # h1 is light
    assert not is_dark_square(-1, 0)
    assert not is_dark_square(0, 8)


def test_square_name():
    assert square_name(7, 0) == "a1"
    assert square_name(0, 7) == "h8"
    assert square_name(0, 0) == "a8"
    with pytest.raises(ValueError):
        square_name(8, 0)


def test_parse_square():
    assert parse_square("a1") == (7, 0)
    assert parse_square("h8") == (0, 7)
    assert parse_square("d4") == (4, 3)
    for bad in ("", "a", "i1", "a0", "a9", "abc", "1a"):
        with pytest.raises(ValueError):
            parse_square(bad)


def test_square_name_parse_roundtrip():
    for row in range(SIZE):
        for col in range(SIZE):
            assert parse_square(square_name(row, col)) == (row, col)


def test_get_set_remove():
    board = Board()
    assert board.get(7, 0) is None
    piece = Piece.man(Color.RED)
    board.set(7, 0, piece)
    assert board.get(7, 0) is piece
    assert board.remove(7, 0) is piece
    assert board.get(7, 0) is None
    assert board.remove(7, 0) is None


def test_set_rejects_off_board_and_light_squares():
    board = Board()
    with pytest.raises(ValueError):
        board.set(8, 0, Piece.man(Color.RED))
    with pytest.raises(ValueError):
        board.set(0, 0, Piece.man(Color.RED))  # a8 is light
    assert board.get(-1, 0) is None


def test_in_bounds():
    assert in_bounds(0, 0) and in_bounds(7, 7)
    assert not in_bounds(-1, 0) and not in_bounds(0, 8)


def test_copy_is_independent():
    board = Board.initial()
    clone = board.copy()
    assert clone == board
    clone.remove(5, 0)
    assert clone != board
    assert board.count(Color.RED) == 12
    assert clone.count(Color.RED) == 11


def test_render_board_initial():
    lines = render_board(Board.initial()).splitlines()
    assert lines[0] == "   a  b  c  d  e  f  g  h"
    assert lines[1].startswith("8") and "b" in lines[1]  # black men on rank 8
    assert lines[4].startswith("5") and "." in lines[4]  # empty middle row
    assert lines[8].startswith("1") and "r" in lines[8]  # red men on rank 1
    assert lines[9] == lines[0]
    assert len(lines) == 10
