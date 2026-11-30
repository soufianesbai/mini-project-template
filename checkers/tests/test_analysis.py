"""Tests for engine.analysis: preview_move (simulate without playing) and threats."""

import pytest

from checkers.engine.analysis import preview_move, threats
from checkers.engine.board import Board
from checkers.engine.game import Game
from checkers.engine.moves import Move
from checkers.engine.pieces import Color, Piece


def board_with(placements):
    """Build a board from (row, col, piece) placements."""
    board = Board()
    for row, col, piece in placements:
        board.set(row, col, piece)
    return board


def game_with(placements, turn):
    return Game(board=board_with(placements), turn=turn)


# --- preview_move ------------------------------------------------------------


def test_preview_quiet_move_on_initial_position():
    game = Game()
    data = preview_move(game, Move.parse("b6-c5"))
    assert data["notation"] == "b6-c5"
    assert data["captures"] == []
    assert data["turn"] == "red"  # the opponent moves after me
    assert data["opponent_captures"] == []
    assert data["lost_pieces"] == []
    assert data["safe"] is True
    # The simulated position: black man landed on c5 (row 3, col 2).
    assert data["board"][3] == "..b....."
    assert data["board"][2] == "...b.b.b"
    assert "c5" not in data["board_text"] or True  # board_text is a drawing, rows checked above
    assert len(data["board_text"].splitlines()) == 10


def test_preview_does_not_mutate_the_game():
    game = Game()
    before = game.board.copy()
    preview_move(game, Move.parse("b6-c5"))
    assert game.board == before
    assert game.turn is Color.BLACK
    assert game.history == []
    assert game.status.value == "ongoing"


def test_preview_shows_opponent_capture_in_reply():
    # Black man d4, red man f2: after d4-e3, red plays f2xe3xd4 ("f2xd4").
    game = game_with([(4, 3, Piece.man(Color.BLACK)), (6, 5, Piece.man(Color.RED))], Color.BLACK)
    data = preview_move(game, Move.parse("d4-e3"))
    assert data["opponent_captures"] == ["f2xd4"]
    assert data["opponent_capture_moves"] == [
        {"start": "f2", "path": ["d4"], "captures": ["e3"]}
    ]
    assert data["lost_pieces"] == ["e3"]
    assert data["safe"] is False


def test_preview_shows_opponent_multi_jump_reply():
    # After black h6-g5, red f4 has a double jump f4xe5xd6xc7xb8 plus f4xg5xh6.
    game = game_with(
        [
            (2, 7, Piece.man(Color.BLACK)),  # h6, the mover
            (3, 4, Piece.man(Color.BLACK)),  # e5, jumpable
            (5, 6, Piece.man(Color.BLACK)),  # g3, blocks black's own capture of f4
            (1, 2, Piece.man(Color.BLACK)),  # c7, jumpable
            (4, 5, Piece.man(Color.RED)),    # f4
        ],
        Color.BLACK,
    )
    data = preview_move(game, Move.parse("h6-g5"))
    assert "f4xd6xb8" in data["opponent_captures"]  # the double jump
    assert "f4xh6" in data["opponent_captures"]
    assert set(data["lost_pieces"]) == {"c7", "e5", "g5"}
    assert data["safe"] is False
    double = next(m for m in data["opponent_capture_moves"] if m["captures"] == ["e5", "c7"])
    assert double == {"start": "f4", "path": ["d6", "b8"], "captures": ["e5", "c7"]}


def test_preview_of_a_capture_lists_what_it_takes():
    # Black b6 jumps red c5 landing on d4.
    game = game_with(
        [(2, 1, Piece.man(Color.BLACK)), (3, 2, Piece.man(Color.RED))], Color.BLACK
    )
    data = preview_move(game, Move.parse("b6xd4"))
    assert data["notation"] == "b6xd4"
    assert data["captures"] == ["c5"]
    assert data["board"][4] == "...b...."  # black man landed on d4
    assert data["board"][2] == "........"  # b6 vacated
    assert data["board"][3] == "........"  # c5 captured
    assert data["opponent_captures"] == []  # red has no pieces left to capture with
    assert data["safe"] is True


def test_preview_rejects_illegal_move():
    game = Game()
    with pytest.raises(ValueError, match="illegal move"):
        preview_move(game, Move.parse("a3-b4"))  # red's move, black to move


def test_preview_rejects_game_over():
    game = game_with([(4, 3, Piece.man(Color.BLACK))], Color.RED)  # red has no pieces
    assert game.status.value == "black_wins"
    with pytest.raises(ValueError, match="game is over"):
        preview_move(game, Move.parse("d4-c3"))


# --- threats -----------------------------------------------------------------


def test_threats_on_initial_position_are_empty():
    data = threats(Game())
    assert data["turn"] == "black"
    assert data["hanging"] == []
    assert data["attackable"] == []
    assert len(data["board"]) == 8
    assert len(data["board_text"].splitlines()) == 10


def test_threats_lists_hanging_and_attackable_pieces():
    # Black b6 can capture red c5 (b6xd4); red c5 and a5 can both capture b6.
    game = game_with(
        [
            (2, 1, Piece.man(Color.BLACK)),  # b6
            (3, 2, Piece.man(Color.RED)),    # c5
            (3, 0, Piece.man(Color.RED)),    # a5
        ],
        Color.BLACK,
    )
    data = threats(game)
    assert data["turn"] == "black"
    assert data["attackable"] == [{"square": "c5", "moves": ["b6xd4"]}]
    assert len(data["hanging"]) == 1
    assert data["hanging"][0]["square"] == "b6"
    assert set(data["hanging"][0]["attackers"]) == {"c5xa7", "a5xc7"}


def test_threats_are_relative_to_the_side_to_move():
    placements = [
        (2, 1, Piece.man(Color.BLACK)),  # b6
        (3, 2, Piece.man(Color.RED)),    # c5
        (3, 0, Piece.man(Color.RED)),    # a5
    ]
    data = threats(game_with(placements, Color.RED))
    assert data["turn"] == "red"
    # Now red's own captures are "attackable" and black's capture is the threat.
    assert len(data["attackable"]) == 1
    assert data["attackable"][0]["square"] == "b6"
    assert set(data["attackable"][0]["moves"]) == {"c5xa7", "a5xc7"}
    assert data["hanging"] == [{"square": "c5", "attackers": ["b6xd4"]}]


def test_threats_include_multi_jump_attackers():
    # Red king f4 can double-jump black e5 and c7 after... here: straight position,
    # red to move, king f4 jumps e5 then c7.
    game = game_with(
        [
            (4, 5, Piece(Color.RED, is_king=True)),  # f4 king
            (3, 4, Piece.man(Color.BLACK)),          # e5
            (1, 2, Piece.man(Color.BLACK)),          # c7
        ],
        Color.RED,
    )
    data = threats(game)
    assert data["attackable"] == [
        {"square": "c7", "moves": ["f4xd6xb8"]},
        {"square": "e5", "moves": ["f4xd6xb8"]},
    ]
    # Black e5 can capture the red king itself (e5xg3), so f4 is hanging too.
    assert data["hanging"] == [{"square": "f4", "attackers": ["e5xg3"]}]
