"""A simple random bot: picks a uniformly random legal move. Useful as a
baseline opponent in tests and demos."""

from __future__ import annotations

import random

from ..engine.game import Game
from ..engine.moves import Move


def random_move(game: Game, rng: random.Random | None = None) -> Move | None:
    """A uniformly random legal move for the side to move, or None if there is none."""
    moves = game.legal_moves()
    if not moves:
        return None
    return (rng if rng is not None else random).choice(moves)
