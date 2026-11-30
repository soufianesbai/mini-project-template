"""Tests for the Game state: turns, history, end-of-game, draw rule, serialization."""

import json

import pytest

from checkers.engine.board import Board
from checkers.engine.game import Game, GameStatus
from checkers.engine.moves import Move
from checkers.engine.pieces import Color, Piece


def board_with(placements):
    """Build a board from (row, col, piece) placements."""
    board = Board()
    for row, col, piece in placements:
        board.set(row, col, piece)
    return board


def find_move(game, start, destination):
    """The legal move from start to destination, or fail the test."""
    for move in game.legal_moves():
        if move.start == start and move.destination == destination:
            return move
    raise AssertionError(f"no legal move {start} -> {destination}")


def test_new_game():
    game = Game()
    assert game.board == Board.initial()
    assert game.turn is Color.BLACK  # black moves first
    assert game.history == []


def test_initial_legal_moves_are_blacks():
    game = Game()
    moves = game.legal_moves()
    assert len(moves) == 7
    assert {m.start for m in moves} == {(2, 1), (2, 3), (2, 5), (2, 7)}


def test_play_legal_move_updates_state():
    game = Game()
    move = Move.quiet((2, 1), (3, 0))
    game.play(move)
    assert game.turn is Color.RED
    assert game.history == [move]
    assert game.board.get(3, 0) == Piece.man(Color.BLACK)
    assert game.board.get(2, 1) is None


def test_play_capture_removes_jumped_piece():
    game = Game(
        board=board_with(
            [(2, 3, Piece.man(Color.BLACK)), (3, 2, Piece.man(Color.RED))]
        ),
        turn=Color.BLACK,
    )
    game.play(Move.jump((2, 3), (4, 1), (3, 2)))
    assert game.board.get(4, 1) == Piece.man(Color.BLACK)
    assert game.board.get(3, 2) is None
    assert game.board.count(Color.RED) == 0


def test_play_rejects_illegal_moves():
    game = Game()
    with pytest.raises(ValueError):
        game.play(Move.quiet((5, 0), (4, 1)))  # red piece on black's turn
    with pytest.raises(ValueError):
        game.play(Move.quiet((2, 1), (4, 3)))  # two squares, not a jump
    with pytest.raises(ValueError):
        game.play(Move.quiet((2, 1), (1, 0)))  # backward for a black man
    with pytest.raises(ValueError):
        game.play(Move.quiet((0, 1), (1, 0)))  # occupied by... own piece? no: empty but not a black move
    # State is unchanged after rejected moves.
    assert game.turn is Color.BLACK
    assert game.history == []
    assert game.board == Board.initial()


def test_turn_alternates_between_players():
    game = Game()
    game.play(Move.quiet((2, 1), (3, 0)))
    assert game.turn is Color.RED
    game.play(find_move(game, (5, 0), (4, 1)))
    assert game.turn is Color.BLACK
    assert len(game.history) == 2


# --- end of game: win/loss ---------------------------------------------------


def test_new_game_is_ongoing():
    assert Game().status is GameStatus.ONGOING
    assert Game().winner is None


def test_win_by_capturing_all_pieces():
    game = Game(
        board=board_with(
            [(2, 3, Piece.man(Color.BLACK)), (3, 2, Piece.man(Color.RED))]
        ),
        turn=Color.BLACK,
    )
    assert game.status is GameStatus.ONGOING
    game.play(Move.jump((2, 3), (4, 1), (3, 2)))
    assert game.status is GameStatus.BLACK_WINS
    assert game.winner is Color.BLACK
    assert game.legal_moves() == []


def test_side_with_no_pieces_loses_immediately():
    game = Game(board=board_with([(0, 1, Piece.man(Color.RED))]), turn=Color.RED)
    assert game.status is GameStatus.BLACK_WINS
    assert game.winner is Color.BLACK


def test_side_with_no_legal_moves_loses():
    # Red to move: its only man sits on row 0, blocked by black men on (1, 0)
    # and (1, 2) — no simple move and no jump (landing squares are off-board).
    game = Game(
        board=board_with(
            [
                (0, 1, Piece.man(Color.RED)),
                (1, 0, Piece.man(Color.BLACK)),
                (1, 2, Piece.man(Color.BLACK)),
            ]
        ),
        turn=Color.RED,
    )
    assert game.status is GameStatus.BLACK_WINS


def test_play_after_game_over_is_rejected():
    game = Game(board=board_with([(0, 1, Piece.man(Color.RED))]), turn=Color.RED)
    with pytest.raises(ValueError):
        game.play(Move.quiet((0, 1), (1, 0)))


# --- draw rule: 40 moves per side without a capture or a man move ------------


def test_draw_after_40_moves_per_side_of_king_moves():
    board = board_with(
        [
            (4, 3, Piece(Color.BLACK, is_king=True)),
            (0, 1, Piece(Color.RED, is_king=True)),
        ]
    )
    game = Game(board=board, turn=Color.BLACK, halfmove_clock=79)
    game.play(Move.quiet((4, 3), (3, 2)))  # a king move: clock reaches 80
    assert game.halfmove_clock == 80
    assert game.status is GameStatus.DRAW
    assert game.winner is None


def test_draw_clock_resets_on_capture():
    board = board_with(
        [
            (2, 3, Piece.man(Color.BLACK)),
            (3, 2, Piece.man(Color.RED)),
            (0, 7, Piece(Color.RED, is_king=True)),
        ]
    )
    game = Game(board=board, turn=Color.BLACK, halfmove_clock=79)
    game.play(Move.jump((2, 3), (4, 1), (3, 2)))
    assert game.halfmove_clock == 0
    assert game.status is GameStatus.ONGOING


def test_draw_clock_resets_on_man_move():
    board = board_with(
        [
            (4, 3, Piece.man(Color.BLACK)),
            (0, 1, Piece(Color.RED, is_king=True)),
        ]
    )
    game = Game(board=board, turn=Color.BLACK, halfmove_clock=79)
    game.play(Move.quiet((4, 3), (5, 2)))
    assert game.halfmove_clock == 0
    assert game.status is GameStatus.ONGOING


def test_king_move_increments_draw_clock():
    board = board_with(
        [
            (4, 3, Piece(Color.BLACK, is_king=True)),
            (0, 1, Piece(Color.RED, is_king=True)),
        ]
    )
    game = Game(board=board, turn=Color.BLACK, halfmove_clock=5)
    game.play(Move.quiet((4, 3), (3, 2)))
    assert game.halfmove_clock == 6


# --- serialization (to_dict / from_dict) -------------------------------------


def test_to_dict_is_json_serializable():
    data = Game().to_dict()
    json.dumps(data)
    assert data["turn"] == "black"
    assert data["status"] == "ongoing"
    assert data["halfmove_clock"] == 0
    assert data["history"] == []
    assert data["board"][0] == ".b.b.b.b"
    assert data["board"][7] == "r.r.r.r."
    assert len(data["board"]) == 8 and all(len(row) == 8 for row in data["board"])


def test_roundtrip_new_game():
    game = Game()
    assert Game.from_dict(json.loads(json.dumps(game.to_dict()))) == game


def test_roundtrip_after_moves_with_capture():
    game = Game(
        board=board_with(
            [
                (2, 3, Piece.man(Color.BLACK)),
                (3, 2, Piece.man(Color.RED)),
                (3, 4, Piece.man(Color.RED)),
            ]
        ),
        turn=Color.BLACK,
    )
    game.play(Move.jump((2, 3), (4, 1), (3, 2)))
    game.play(find_move(game, (3, 4), (2, 5)))
    clone = Game.from_dict(json.loads(json.dumps(game.to_dict())))
    assert clone == game
    assert clone.history == game.history
    assert clone.board == game.board
    assert clone.status is GameStatus.ONGOING


def test_roundtrip_terminal_game():
    game = Game(
        board=board_with(
            [(2, 3, Piece.man(Color.BLACK)), (3, 2, Piece.man(Color.RED))]
        ),
        turn=Color.BLACK,
    )
    game.play(Move.jump((2, 3), (4, 1), (3, 2)))
    clone = Game.from_dict(game.to_dict())
    assert clone.status is GameStatus.BLACK_WINS
    assert clone == game


def test_from_dict_rejects_bad_input():
    data = Game().to_dict()
    bad_board = dict(data, board=["......."] * 8)
    with pytest.raises(ValueError):
        Game.from_dict(bad_board)  # rows of 7 chars, not 8
    bad_symbol = dict(data, board=["........"] * 7 + [".x......"])
    with pytest.raises(ValueError):
        Game.from_dict(bad_symbol)
    with pytest.raises(ValueError):
        Game.from_dict(dict(data, turn="green"))
    with pytest.raises(ValueError):
        Game.from_dict(dict(data, status="maybe"))
    with pytest.raises(ValueError):
        Game.from_dict(dict(data, halfmove_clock=-1))
