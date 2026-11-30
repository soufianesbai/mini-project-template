"""Terminal client for English draughts.

One-shot, file-based commands for agents (all read/write the same JSON file,
default ./checkers-game.json, changed with --file; add --json for machine-
readable output): new, show, moves, play <notation>, bot.
"""

from __future__ import annotations

import argparse
import json
import sys

from ..api.sessions import DEFAULT_BOT_DEPTH, Session, session_from_dict, session_view
from ..bot.search import best_move
from ..engine.board import render_board
from ..engine.game import Game, GameStatus
from ..engine.moves import Move
from ..engine.pieces import Color

DEFAULT_FILE = "checkers-game.json"


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--file", default=DEFAULT_FILE, help=f"saved game file (default: {DEFAULT_FILE})"
    )
    common.add_argument("--json", action="store_true", help="print machine-readable JSON")

    parser = argparse.ArgumentParser(
        prog="checkers-cli", description="English draughts in the terminal."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_game_options(p: argparse.ArgumentParser) -> None:
        p.add_argument("--color", choices=["black", "red"], default="black",
                       help="your color (default: black)")
        p.add_argument("--two-players", action="store_true",
                       help="play against a human on this machine instead of the bot")
        p.add_argument("--depth", type=int, default=DEFAULT_BOT_DEPTH,
                       help=f"bot search depth (default: {DEFAULT_BOT_DEPTH})")

    p_new = sub.add_parser("new", parents=[common], help="create a game and save it to --file")
    add_game_options(p_new)
    p_new.set_defaults(func=cmd_new)

    p_show = sub.add_parser("show", parents=[common], help="show the saved game")
    p_show.set_defaults(func=cmd_show)

    p_moves = sub.add_parser("moves", parents=[common], help="list legal moves of the saved game")
    p_moves.set_defaults(func=cmd_moves)

    p_play = sub.add_parser("play", parents=[common], help="play a move on the saved game")
    p_play.add_argument("notation", help="move notation, e.g. c3-d4 or c3xe5xg7")
    p_play.set_defaults(func=cmd_play)

    p_bot = sub.add_parser("bot", parents=[common], help="let the bot move in the saved game")
    p_bot.set_defaults(func=cmd_bot)

    return parser


def _load(path: str) -> Session:
    try:
        with open(path, encoding="utf-8") as fh:
            return session_from_dict(json.load(fh))
    except FileNotFoundError:
        raise ValueError(f"no saved game at {path} — run 'new' first") from None


def _save(path: str, session: Session) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(session_view(session), fh, indent=2)


def _view(session: Session) -> dict:
    view = session_view(session)
    view["board_text"] = render_board(session.game.board)
    return view


def _emit(args: argparse.Namespace, view: dict, text: str) -> None:
    if args.json:
        print(json.dumps(view, indent=2))
    else:
        print(text)


def cmd_new(args: argparse.Namespace) -> int:
    session = Session(
        game=Game(),
        human_color=Color(args.color),
        vs_bot=not args.two_players,
        bot_depth=args.depth,
    )
    _save(args.file, session)
    view = _view(session)
    mode = f"bot (depth {session.bot_depth})" if session.vs_bot else "two players"
    _emit(
        args,
        view,
        f"new game {session.id}: you are {session.human_color.value}, vs {mode}"
        f" — saved to {args.file}\n{view['board_text']}",
    )
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    view = _view(_load(args.file))
    game = view["game"]
    text = (
        f"{view['board_text']}\nturn: {game['turn']}  status: {game['status']}"
        f"  moves played: {len(game['history'])}"
    )
    _emit(args, view, text)
    return 0


def cmd_moves(args: argparse.Namespace) -> int:
    session = _load(args.file)
    moves = session.game.legal_moves()
    data = {
        "turn": session.game.turn.value,
        "notations": [m.notation() for m in moves],
        "moves": [m.to_dict() for m in moves],
    }
    _emit(args, data, f"{session.game.turn.value} to move: " + " ".join(data["notations"]))
    return 0


def cmd_play(args: argparse.Namespace) -> int:
    session = _load(args.file)
    game = session.game
    if game.status is not GameStatus.ONGOING:
        raise ValueError(f"game is over ({game.status.value})")
    move = Move.parse(args.notation)
    game.play(move)
    _save(args.file, session)
    view = _view(session)
    _emit(args, view, f"played {move.notation()}\n{view['board_text']}")
    return 0


def cmd_bot(args: argparse.Namespace) -> int:
    session = _load(args.file)
    game = session.game
    if not session.vs_bot:
        raise ValueError("this game is not against the bot")
    if game.status is not GameStatus.ONGOING:
        raise ValueError(f"game is over ({game.status.value})")
    if game.turn is session.human_color:
        raise ValueError("it is not the bot's turn")
    move = best_move(game, depth=session.bot_depth)
    if move is None:
        raise ValueError("bot has no legal move")
    game.play(move)
    _save(args.file, session)
    view = _view(session)
    view["bot_move"] = move.notation()
    _emit(args, view, f"bot plays {move.notation()}\n{view['board_text']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
