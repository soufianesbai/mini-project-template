"""Game state: current turn, move history, applying moves, and win/draw detection."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from . import rules
from .board import SIZE, Board
from .moves import Move
from .pieces import Color, Piece

#: Draw after this many moves per side without a capture or a man moving.
DRAW_MOVES_PER_SIDE = 40


class GameStatus(Enum):
    ONGOING = "ongoing"
    BLACK_WINS = "black_wins"
    RED_WINS = "red_wins"
    DRAW = "draw"


@dataclass
class Game:
    """A game of English draughts: board, side to move, and move history.

    Black moves first. Use play() to make a move for the side to move;
    illegal moves are rejected with ValueError. The status is recomputed after
    every move: the side to move loses if it has no pieces or no legal move,
    and the game is drawn after DRAW_MOVES_PER_SIDE moves per side without a
    capture or a man moving.
    """

    board: Board = field(default_factory=Board.initial)
    turn: Color = Color.BLACK
    history: list[Move] = field(default_factory=list)
    status: GameStatus = GameStatus.ONGOING
    halfmove_clock: int = 0  # half-moves since the last capture or man move

    def __post_init__(self) -> None:
        self._update_status()

    @property
    def winner(self) -> Color | None:
        """The winning color, or None if the game is ongoing or drawn."""
        if self.status is GameStatus.BLACK_WINS:
            return Color.BLACK
        if self.status is GameStatus.RED_WINS:
            return Color.RED
        return None

    def legal_moves(self) -> list[Move]:
        """Legal moves for the side to move (empty once the game is over)."""
        if self.status is not GameStatus.ONGOING:
            return []
        return rules.legal_moves(self.board, self.turn)

    def play(self, move: Move) -> None:
        """Play `move` for the side to move, then pass the turn to the opponent."""
        if self.status is not GameStatus.ONGOING:
            raise ValueError(f"game is over ({self.status.value})")
        if move not in self.legal_moves():
            raise ValueError(f"illegal move for {self.turn.value}: {move.notation()}")
        piece = self.board.get(*move.start)
        self.board = rules.apply_move(self.board, move)
        self.history.append(move)
        if move.is_capture or not piece.is_king:
            self.halfmove_clock = 0
        else:
            self.halfmove_clock += 1
        self.turn = self.turn.opponent
        self._update_status()

    def _update_status(self) -> None:
        """Recompute the status for the side to move."""
        if self.board.count(self.turn) == 0 or not rules.legal_moves(self.board, self.turn):
            self.status = (
                GameStatus.BLACK_WINS if self.turn is Color.RED else GameStatus.RED_WINS
            )
        elif self.halfmove_clock >= 2 * DRAW_MOVES_PER_SIDE:
            self.status = GameStatus.DRAW

    def to_dict(self) -> dict:
        """JSON-serializable state: board as 8 strings of piece symbols ('.' for
        empty), turn, status, draw clock, and the move history."""
        rows = [
            "".join(
                piece.symbol if (piece := self.board.get(row, col)) is not None else "."
                for col in range(SIZE)
            )
            for row in range(SIZE)
        ]
        return {
            "board": rows,
            "turn": self.turn.value,
            "status": self.status.value,
            "halfmove_clock": self.halfmove_clock,
            "history": [move.to_dict() for move in self.history],
        }

    @classmethod
    def from_dict(cls, data: dict) -> Game:
        """Rebuild a Game from to_dict() output. Raises ValueError on bad input."""
        rows = data["board"]
        if (
            not isinstance(rows, list)
            or len(rows) != SIZE
            or any(not isinstance(row, str) or len(row) != SIZE for row in rows)
        ):
            raise ValueError("board must be 8 strings of 8 squares")
        board = Board()
        for row, chars in enumerate(rows):
            for col, char in enumerate(chars):
                if char != ".":
                    board.set(row, col, Piece.from_symbol(char))
        clock = data["halfmove_clock"]
        if not isinstance(clock, int) or clock < 0:
            raise ValueError("halfmove_clock must be a non-negative integer")
        return cls(
            board=board,
            turn=Color(data["turn"]),
            history=[Move.from_dict(m) for m in data["history"]],
            status=GameStatus(data["status"]),
            halfmove_clock=clock,
        )
