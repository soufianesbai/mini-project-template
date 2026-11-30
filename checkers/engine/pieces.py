"""Piece model: colors, men vs kings, and promotion (kinging) helpers."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Color(Enum):
    """The two sides. Black moves first. Red starts on rows 5-7 moving up, black on rows 0-2 moving down."""

    RED = "red"
    BLACK = "black"

    @property
    def opponent(self) -> Color:
        """The other side."""
        return Color.BLACK if self is Color.RED else Color.RED

    @property
    def forward(self) -> int:
        """Row delta for this color's men: red moves toward row 0, black toward row 7."""
        return -1 if self is Color.RED else 1

    @property
    def king_row(self) -> int:
        """The farthest row for this color's men: row 0 for red, row 7 for black."""
        return 0 if self is Color.RED else 7


@dataclass(frozen=True)
class Piece:
    """A piece on the board: a man or a king of one color."""

    color: Color
    is_king: bool = False

    @classmethod
    def man(cls, color: Color) -> Piece:
        """Create an uncrowned man of the given color."""
        return cls(color, is_king=False)

    @property
    def symbol(self) -> str:
        """One-letter display symbol: 'r'/'R' for red, 'b'/'B' for black (uppercase = king)."""
        if self.color is Color.RED:
            return "R" if self.is_king else "r"
        return "B" if self.is_king else "b"

    @classmethod
    def from_symbol(cls, symbol: str) -> Piece:
        """Inverse of `symbol`: 'r'/'R' red man/king, 'b'/'B' black man/king."""
        if symbol not in ("r", "R", "b", "B"):
            raise ValueError(f"invalid piece symbol: {symbol!r}")
        color = Color.RED if symbol in ("r", "R") else Color.BLACK
        return cls(color, is_king=symbol.isupper())

    def promoted(self) -> Piece:
        """Return the kinged version of this piece."""
        return Piece(self.color, is_king=True)
