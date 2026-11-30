"""Game state: current turn, move history, applying moves, and win/draw detection."""

from __future__ import annotations

from dataclasses import dataclass, field

from . import rules
from .board import Board
from .moves import Move
from .pieces import Color


@dataclass
class Game:
    """A game of English draughts: board, side to move, and move history.

    Black moves first. Use play() to make a move for the side to move;
    illegal moves are rejected with ValueError.
    """

    board: Board = field(default_factory=Board.initial)
    turn: Color = Color.BLACK
    history: list[Move] = field(default_factory=list)

    def legal_moves(self) -> list[Move]:
        """Legal moves for the side to move."""
        return rules.legal_moves(self.board, self.turn)

    def play(self, move: Move) -> None:
        """Play `move` for the side to move, then pass the turn to the opponent."""
        if move not in self.legal_moves():
            raise ValueError(f"illegal move for {self.turn.value}: {move.notation()}")
        self.board = rules.apply_move(self.board, move)
        self.history.append(move)
        self.turn = self.turn.opponent
