"""Bot tests: evaluation function, move legality, and basic strength sanity checks."""

import random
import time

import pytest

from checkers.bot.evaluation import (
    ADVANCE_BONUS,
    BACK_ROW_BONUS,
    KING_VALUE,
    MAN_VALUE,
    MOBILITY_BONUS,
    evaluate,
)
from checkers.bot.random_bot import random_move
from checkers.bot.search import best_move
from checkers.engine.board import Board
from checkers.engine.game import Game, GameStatus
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


# --- minimax with alpha-beta --------------------------------------------------


def test_best_move_is_always_legal():
    game = Game()
    for _ in range(8):
        move = best_move(game, depth=3)
        assert move in game.legal_moves()
        game.play(move)


def test_best_move_returns_none_when_no_legal_moves():
    finished = Game(board=board_with([(0, 1, Piece.man(Color.RED))]), turn=Color.RED)
    assert best_move(finished, depth=3) is None


def test_best_move_rejects_bad_depth():
    with pytest.raises(ValueError):
        best_move(Game(), depth=0)


def test_best_move_takes_free_piece():
    # The only legal moves are captures (mandatory capture); the bot must take one.
    game = Game(
        board=board_with(
            [
                (2, 3, Piece.man(Color.BLACK)),
                (3, 2, Piece.man(Color.RED)),
                (0, 1, Piece(Color.RED, is_king=True)),
            ]
        ),
        turn=Color.BLACK,
    )
    move = best_move(game, depth=2)
    assert move is not None and move.is_capture
    assert move.captures == ((3, 2),)


def test_best_move_prefers_capturing_a_king_over_a_man():
    game = Game(
        board=board_with(
            [
                (4, 3, Piece.man(Color.BLACK)),
                (5, 2, Piece.man(Color.RED)),  # capturable, lands (6, 1)
                (5, 4, Piece(Color.RED, is_king=True)),  # capturable, lands (6, 5)
            ]
        ),
        turn=Color.BLACK,
    )
    move = best_move(game, depth=2)
    assert move is not None
    assert move.captures == ((5, 4),)  # the king, not the man


def test_best_move_finds_winning_capture():
    game = Game(
        board=board_with(
            [(2, 3, Piece.man(Color.BLACK)), (3, 2, Piece.man(Color.RED))]
        ),
        turn=Color.BLACK,
    )
    move = best_move(game, depth=2)
    game.play(move)
    assert game.status is GameStatus.BLACK_WINS


def test_best_move_depth4_finishes_in_reasonable_time():
    game = Game()
    start = time.perf_counter()
    move = best_move(game, depth=4)
    elapsed = time.perf_counter() - start
    assert move in game.legal_moves()
    assert elapsed < 5.0  # typically ~0.1s


# --- random bot ---------------------------------------------------------------


def test_random_bot_always_plays_legal_move():
    game = Game()
    rng = random.Random(42)
    for _ in range(10):
        move = random_move(game, rng)
        if move is None:
            break
        assert move in game.legal_moves()
        game.play(move)


def test_random_bot_returns_none_when_game_over():
    finished = Game(board=board_with([(0, 1, Piece.man(Color.RED))]), turn=Color.RED)
    assert random_move(finished) is None
