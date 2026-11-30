"""Tests for the piece model: colors, men vs kings, promotion."""

import pytest

from checkers.engine.pieces import Color, Piece


def test_opponent():
    assert Color.RED.opponent is Color.BLACK
    assert Color.BLACK.opponent is Color.RED


def test_forward_direction():
    # Red starts at the bottom (rows 5-7) and moves up; black moves down.
    assert Color.RED.forward == -1
    assert Color.BLACK.forward == 1


def test_king_row():
    assert Color.RED.king_row == 0
    assert Color.BLACK.king_row == 7


def test_man_symbols():
    assert Piece.man(Color.RED).symbol == "r"
    assert Piece.man(Color.BLACK).symbol == "b"
    assert not Piece.man(Color.RED).is_king


def test_king_symbols():
    assert Piece(Color.RED, is_king=True).symbol == "R"
    assert Piece(Color.BLACK, is_king=True).symbol == "B"


def test_promoted():
    red_man = Piece.man(Color.RED)
    king = red_man.promoted()
    assert king.is_king and king.color is Color.RED
    # Original piece is unchanged (pieces are immutable).
    assert not red_man.is_king


def test_piece_is_immutable():
    piece = Piece.man(Color.RED)
    with pytest.raises(AttributeError):
        piece.is_king = True  # type: ignore[misc]


def test_from_symbol():
    assert Piece.from_symbol("r") == Piece.man(Color.RED)
    assert Piece.from_symbol("R") == Piece(Color.RED, is_king=True)
    assert Piece.from_symbol("b") == Piece.man(Color.BLACK)
    assert Piece.from_symbol("B") == Piece(Color.BLACK, is_king=True)
    with pytest.raises(ValueError):
        Piece.from_symbol("x")
    # symbol and from_symbol are inverses
    for piece in (Piece.man(Color.RED), Piece(Color.BLACK, is_king=True)):
        assert Piece.from_symbol(piece.symbol) == piece
