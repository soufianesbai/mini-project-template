"""Board representation: 8x8 grid, play on the 32 dark squares, piece placement and lookup."""

from __future__ import annotations

from typing import Iterator

from .pieces import Color, Piece

SIZE = 8
FILES = "abcdefgh"

#: The four diagonal directions, as (row_delta, col_delta) pairs.
DIRECTIONS = ((-1, -1), (-1, 1), (1, -1), (1, 1))


def in_bounds(row: int, col: int) -> bool:
    """True if (row, col) is a square on the 8x8 board."""
    return 0 <= row < SIZE and 0 <= col < SIZE


def is_dark_square(row: int, col: int) -> bool:
    """True for the 32 playable dark squares: (row + col) odd, so a1 (bottom-left) is dark."""
    return in_bounds(row, col) and (row + col) % 2 == 1


def dark_squares() -> list[tuple[int, int]]:
    """All 32 playable squares, in row-major order."""
    return [(r, c) for r in range(SIZE) for c in range(SIZE) if is_dark_square(r, c)]


def square_name(row: int, col: int) -> str:
    """Algebraic name of a square, e.g. (7, 0) -> 'a1'. Row 0 is rank 8 (top)."""
    if not in_bounds(row, col):
        raise ValueError(f"square out of bounds: ({row}, {col})")
    return f"{FILES[col]}{SIZE - row}"


def parse_square(name: str) -> tuple[int, int]:
    """Inverse of square_name: 'a1' -> (7, 0). Raises ValueError on bad input."""
    if len(name) != 2 or name[0] not in FILES or name[1] not in "12345678":
        raise ValueError(f"invalid square name: {name!r}")
    return SIZE - int(name[1]), FILES.index(name[0])


def render_board(board: Board) -> str:
    """Plain-text drawing of the board with rank/file labels, for agents and the CLI.

    Rank 8 is at the top; '.' is an empty dark square, ' ' a light square,
    and piece symbols are 'r'/'R' (red man/king), 'b'/'B' (black man/king).
    """
    header = "   " + "  ".join(FILES)
    lines = [header]
    for row in range(SIZE):
        cells = []
        for col in range(SIZE):
            piece = board.get(row, col)
            if piece is not None:
                cells.append(piece.symbol)
            elif is_dark_square(row, col):
                cells.append(".")
            else:
                cells.append(" ")
        lines.append(f"{SIZE - row}  " + "  ".join(cells))
    lines.append(header)
    return "\n".join(lines)


class Board:
    """An 8x8 board. Only dark squares can hold pieces; light squares stay empty."""

    def __init__(self) -> None:
        self._grid: list[list[Piece | None]] = [[None] * SIZE for _ in range(SIZE)]

    @classmethod
    def initial(cls) -> Board:
        """Standard English draughts setup: 12 black men on rows 0-2, 12 red men on rows 5-7."""
        board = cls()
        for row in range(3):
            for col in range(SIZE):
                if is_dark_square(row, col):
                    board.set(row, col, Piece.man(Color.BLACK))
        for row in range(5, SIZE):
            for col in range(SIZE):
                if is_dark_square(row, col):
                    board.set(row, col, Piece.man(Color.RED))
        return board

    def get(self, row: int, col: int) -> Piece | None:
        """The piece on (row, col), or None if the square is empty or off-board."""
        if not in_bounds(row, col):
            return None
        return self._grid[row][col]

    def set(self, row: int, col: int, piece: Piece | None) -> None:
        """Place a piece on (row, col), or clear the square with None."""
        if not in_bounds(row, col):
            raise ValueError(f"square out of bounds: ({row}, {col})")
        if piece is not None and not is_dark_square(row, col):
            raise ValueError(f"pieces only go on dark squares: {square_name(row, col)}")
        self._grid[row][col] = piece

    def remove(self, row: int, col: int) -> Piece | None:
        """Remove and return the piece on (row, col), or None if already empty."""
        piece = self.get(row, col)
        if in_bounds(row, col):
            self._grid[row][col] = None
        return piece

    def pieces(self) -> Iterator[tuple[int, int, Piece]]:
        """Yield (row, col, piece) for every occupied square."""
        for row in range(SIZE):
            for col in range(SIZE):
                piece = self._grid[row][col]
                if piece is not None:
                    yield row, col, piece

    def count(self, color: Color) -> int:
        """Number of pieces of the given color on the board."""
        return sum(1 for _, _, p in self.pieces() if p.color is color)

    def copy(self) -> Board:
        """A deep-enough copy: pieces are immutable, so sharing them is safe."""
        board = Board()
        for row, col, piece in self.pieces():
            board.set(row, col, piece)
        return board

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Board) and self._grid == other._grid

    def __repr__(self) -> str:
        return f"Board({self.count(Color.RED)} red, {self.count(Color.BLACK)} black)"
