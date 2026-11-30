"""Position analysis: move preview and threat detection.

Pure functions over the engine — no I/O, and the game/board passed in is never
mutated, so interfaces (MCP server, CLI, web) can offer "what happens if I
play this?" without touching live game state.
"""

from __future__ import annotations

from . import rules
from .board import SIZE, Board, render_board, square_name
from .game import Game, GameStatus
from .moves import Move


def _board_rows(board: Board) -> list[str]:
    """The board as 8 strings of piece symbols ('.' for empty), like Game.to_dict()."""
    return [
        "".join(
            piece.symbol if (piece := board.get(row, col)) is not None else "."
            for col in range(SIZE)
        )
        for row in range(SIZE)
    ]


def preview_move(game: Game, move: Move) -> dict:
    """Simulate `move` for the side to move without changing `game`.

    Returns a dict with:
    - "move"/"notation"/"captures": the move itself and the squares it captures,
    - "turn": the side to move after this move (the opponent),
    - "board"/"board_text": the resulting position (rows + text drawing),
    - "opponent_captures"/"opponent_capture_moves": every capture the opponent
      could make in reply, as notations and full moves (multi-jumps are single
      chains, e.g. 'f4xd6xb8'),
    - "lost_pieces": the squares of my pieces those reply captures would take,
    - "safe": True when the opponent has no capture in reply.

    Raises ValueError if the game is over or the move is illegal for the side
    to move.
    """
    if game.status is not GameStatus.ONGOING:
        raise ValueError(f"game is over ({game.status.value})")
    if move not in game.legal_moves():
        raise ValueError(f"illegal move for {game.turn.value}: {move.notation()}")
    board = rules.apply_move(game.board, move)
    opponent = game.turn.opponent
    replies = rules.captures(board, opponent)
    return {
        "move": move.to_dict(),
        "notation": move.notation(),
        "captures": [square_name(*c) for c in move.captures],
        "turn": opponent.value,
        "board": _board_rows(board),
        "board_text": render_board(board),
        "opponent_captures": [m.notation() for m in replies],
        "opponent_capture_moves": [m.to_dict() for m in replies],
        "lost_pieces": sorted({square_name(*c) for m in replies for c in m.captures}),
        "safe": not replies,
    }


def threats(game: Game) -> dict:
    """Threat analysis of the current position for the side to move.

    Returns a dict with:
    - "turn", "board", "board_text": the side analyzed and the position,
    - "hanging": my pieces the opponent could capture right now, each as
      {"square", "attackers"} where "attackers" are the opponent's capturing
      move notations that take it,
    - "attackable": enemy pieces I could capture right now, each as
      {"square", "moves"} where "moves" are my capturing move notations.
    """
    color = game.turn
    board = game.board
    hanging: dict[str, list[str]] = {}
    for move in rules.captures(board, color.opponent):
        for captured in move.captures:
            piece = board.get(*captured)
            if piece is not None and piece.color is color:
                hanging.setdefault(square_name(*captured), []).append(move.notation())
    attackable: dict[str, list[str]] = {}
    for move in rules.captures(board, color):
        for captured in move.captures:
            piece = board.get(*captured)
            if piece is not None and piece.color is color.opponent:
                attackable.setdefault(square_name(*captured), []).append(move.notation())
    return {
        "turn": color.value,
        "board": _board_rows(board),
        "board_text": render_board(board),
        "hanging": [
            {"square": square, "attackers": attackers}
            for square, attackers in sorted(hanging.items())
        ],
        "attackable": [
            {"square": square, "moves": moves}
            for square, moves in sorted(attackable.items())
        ],
    }
