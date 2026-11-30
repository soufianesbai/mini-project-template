"""Move representation: quiet moves, single jumps, and multi-jump capture sequences."""

from __future__ import annotations

from dataclasses import dataclass

from .board import parse_square, square_name

#: A square on the board, as (row, col).
Square = tuple[int, int]


@dataclass(frozen=True)
class Move:
    """A move on the board.

    `start` is the origin square; `path` holds the landing square(s) after it
    (one for a quiet move or a single jump, more for a multi-jump). `captures`
    holds the jumped squares, one per jump; it is empty for a quiet move.
    """

    start: Square
    path: tuple[Square, ...]
    captures: tuple[Square, ...] = ()

    def __post_init__(self) -> None:
        if not self.path:
            raise ValueError("a move needs at least one landing square")
        if self.captures and len(self.captures) != len(self.path):
            raise ValueError("each jump must capture exactly one piece")

    @classmethod
    def quiet(cls, start: Square, to: Square) -> Move:
        """A one-square move without a capture."""
        return cls(start, (to,), ())

    @classmethod
    def jump(cls, start: Square, to: Square, captured: Square) -> Move:
        """A single jump over `captured` landing on `to`."""
        return cls(start, (to,), (captured,))

    @property
    def is_capture(self) -> bool:
        """True if this move captures at least one piece."""
        return bool(self.captures)

    @property
    def destination(self) -> Square:
        """The final landing square."""
        return self.path[-1]

    def extended(self, to: Square, captured: Square) -> Move:
        """Append another jump to this capture sequence (multi-jump)."""
        return Move(self.start, self.path + (to,), self.captures + (captured,))

    def notation(self) -> str:
        """Algebraic notation: 'a3-b4' quiet, 'd4xb2' jump, 'd4xb2xd8' multi-jump."""
        sep = "x" if self.is_capture else "-"
        return sep.join(square_name(r, c) for r, c in (self.start, *self.path))

    def to_dict(self) -> dict:
        """JSON-serializable form: square names for start, landings, captures."""
        return {
            "start": square_name(*self.start),
            "path": [square_name(*s) for s in self.path],
            "captures": [square_name(*s) for s in self.captures],
        }

    @classmethod
    def from_dict(cls, data: dict) -> Move:
        """Inverse of to_dict(). Raises ValueError/KeyError on bad input."""
        return cls(
            parse_square(data["start"]),
            tuple(parse_square(s) for s in data["path"]),
            tuple(parse_square(s) for s in data["captures"]),
        )

    @classmethod
    def parse(cls, text: str) -> Move:
        """Parse algebraic notation: 'c3-d4' quiet, 'c3xe5' jump, 'c3xe5xg7'
        multi-jump. The jumped square of each jump is the midpoint between
        the two squares it connects. Raises ValueError on bad input."""
        text = text.strip()
        if "x" in text:
            sep = "x"
        elif "-" in text:
            sep = "-"
        else:
            raise ValueError(f"invalid move notation: {text!r}")
        try:
            squares = [parse_square(part) for part in text.split(sep)]
        except ValueError as exc:
            raise ValueError(f"invalid move notation: {text!r}") from exc
        if len(squares) < 2:
            raise ValueError(f"invalid move notation: {text!r}")
        start, path = squares[0], tuple(squares[1:])
        step = 2 if sep == "x" else 1
        captures = []
        prev = start
        for to in path:
            dr, dc = to[0] - prev[0], to[1] - prev[1]
            if abs(dr) != step or abs(dc) != step:
                raise ValueError(f"invalid move notation: {text!r}")
            if sep == "x":
                captures.append(((prev[0] + to[0]) // 2, (prev[1] + to[1]) // 2))
            prev = to
        return cls(start, path, tuple(captures))

    def __str__(self) -> str:
        return self.notation()
