"""Tests for the Move representation."""

import json

import pytest

from checkers.engine.moves import Move


def test_quiet_move():
    move = Move.quiet((5, 0), (4, 1))
    assert not move.is_capture
    assert move.destination == (4, 1)
    assert move.captures == ()
    assert move.notation() == "a3-b4"
    assert str(move) == "a3-b4"


def test_jump_move():
    move = Move.jump((4, 3), (6, 1), (5, 2))
    assert move.is_capture
    assert move.destination == (6, 1)
    assert move.captures == ((5, 2),)
    assert move.notation() == "d4xb2"


def test_extended_multi_jump():
    move = Move.jump((4, 3), (6, 1), (5, 2)).extended((4, 3), (3, 2))
    assert move.is_capture
    assert move.destination == (4, 3)
    assert move.captures == ((5, 2), (3, 2))
    assert move.notation() == "d4xb2xd4"


def test_invalid_moves():
    with pytest.raises(ValueError):
        Move((0, 0), ())  # no landing square
    with pytest.raises(ValueError):
        Move((0, 0), ((2, 1), (4, 0)), ((3, 0),))  # two jumps, one capture


def test_move_dict_roundtrip():
    move = Move.jump((4, 3), (6, 1), (5, 2)).extended((4, 3), (3, 2))
    data = move.to_dict()
    json.dumps(data)
    assert data == {
        "start": "d4",
        "path": ["b2", "d4"],
        "captures": ["c3", "c5"],
    }
    assert Move.from_dict(data) == move
    quiet = Move.quiet((5, 0), (4, 1))
    assert Move.from_dict(json.loads(json.dumps(quiet.to_dict()))) == quiet


def test_parse_quiet_notation():
    assert Move.parse("c3-d4") == Move.quiet((5, 2), (4, 3))
    assert Move.parse(" a1-b2 ") == Move.quiet((7, 0), (6, 1))


def test_parse_jump_notation():
    # The jumped square is the midpoint between the connected squares.
    assert Move.parse("c3xe5") == Move.jump((5, 2), (3, 4), (4, 3))


def test_parse_multi_jump_notation():
    move = Move.parse("c3xe5xg7")
    assert move == Move.jump((5, 2), (3, 4), (4, 3)).extended((1, 6), (2, 5))
    assert move.notation() == "c3xe5xg7"


def test_parse_notation_roundtrip():
    for move in (Move.quiet((5, 2), (4, 3)), Move.parse("c3xe5xg7")):
        assert Move.parse(move.notation()) == move


def test_parse_invalid_notation():
    for bad in ("", "c3", "c3-d4xe5", "i9-j8", "c3-d5", "c3xd4"):
        with pytest.raises(ValueError):
            Move.parse(bad)
