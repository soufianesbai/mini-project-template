"""Terminal client for English draughts.

`play` starts an interactive terminal game (vs the bot or, with
--two-players, a human on the same machine). The one-shot, file-based
commands for agents all read/write the same JSON file (default
./checkers-game.json, changed with --file; add --json for machine-readable
output): new, show, moves, play <notation>, bot, preview <notation>,
threats. `preview` and `threats` are read-only: they analyze the saved
game without changing it. `export` writes the saved game to a portable
JSON file, and `replay` steps through a saved game move by move in the
terminal (press enter for the next move).
"""

from __future__ import annotations

import argparse
import json
import sys

from ..api.sessions import DEFAULT_BOT_DEPTH, Session, session_from_dict, session_view
from ..bot.search import best_move
from ..engine import analysis, history
from ..engine.board import render_board
from ..engine.game import Game, GameStatus
from ..engine.moves import Move
from ..engine.pieces import Color

DEFAULT_FILE = "checkers-game.json"
DEFAULT_EXPORT = "checkers-export.json"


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

    p_play = sub.add_parser(
        "play", parents=[common], help="interactive game; with a notation, a one-shot move on --file"
    )
    p_play.add_argument("notation", nargs="?", help="move notation, e.g. c3-d4 (one-shot mode)")
    add_game_options(p_play)
    p_play.set_defaults(func=cmd_play)

    p_bot = sub.add_parser("bot", parents=[common], help="let the bot move in the saved game")
    p_bot.set_defaults(func=cmd_bot)

    p_preview = sub.add_parser(
        "preview",
        parents=[common],
        help="preview a move on the saved game without playing it: position after the move "
        "plus all captures the opponent could make in reply (read-only)",
    )
    p_preview.add_argument("notation", help="move notation, e.g. c3-d4 or c3xe5xg7")
    p_preview.set_defaults(func=cmd_preview)

    p_threats = sub.add_parser(
        "threats",
        parents=[common],
        help="list the side-to-move's hanging pieces and the enemy pieces it can capture "
        "in the saved game (read-only)",
    )
    p_threats.set_defaults(func=cmd_threats)

    p_export = sub.add_parser(
        "export",
        parents=[common],
        help="export the saved game to a portable JSON file (--out) that 'replay' can load back",
    )
    p_export.add_argument(
        "--out", default=DEFAULT_EXPORT, help=f"export file to write (default: {DEFAULT_EXPORT})"
    )
    p_export.set_defaults(func=cmd_export)

    p_replay = sub.add_parser(
        "replay",
        help="replay a saved game move by move in the terminal (press enter for the next move)",
    )
    p_replay.add_argument(
        "source",
        nargs="?",
        help="game file to replay: an 'export' file or a saved game file (default: --file)",
    )
    p_replay.add_argument(
        "--file",
        default=DEFAULT_FILE,
        help=f"saved game file replayed when no source is given (default: {DEFAULT_FILE})",
    )
    p_replay.set_defaults(func=cmd_replay)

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
    if args.notation is None:
        return _play_interactive(args)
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


def cmd_preview(args: argparse.Namespace) -> int:
    session = _load(args.file)
    game = session.game
    if game.status is not GameStatus.ONGOING:
        raise ValueError(f"game is over ({game.status.value})")
    move = Move.parse(args.notation)
    data = analysis.preview_move(game, move)  # simulated on a copy; the file is not saved
    lines = [f"preview {data['notation']} (then {data['turn']} to move)", data["board_text"]]
    if data["captures"]:
        lines.append("your move captures: " + " ".join(data["captures"]))
    if data["opponent_captures"]:
        lines.append("opponent can capture in reply: " + " ".join(data["opponent_captures"]))
        lines.append("your pieces at risk: " + " ".join(data["lost_pieces"]))
    else:
        lines.append("no capture available to the opponent in reply — safe")
    _emit(args, data, "\n".join(lines))
    return 0


def cmd_threats(args: argparse.Namespace) -> int:
    session = _load(args.file)
    data = analysis.threats(session.game)  # read-only
    hanging = ", ".join(f"{h['square']} (by {'/'.join(h['attackers'])})" for h in data["hanging"])
    attackable = ", ".join(f"{a['square']} (with {'/'.join(a['moves'])})" for a in data["attackable"])
    lines = [
        data["board_text"],
        f"{data['turn']} to move",
        f"hanging (opponent can capture): {hanging or 'none'}",
        f"attackable (you can capture): {attackable or 'none'}",
    ]
    _emit(args, data, "\n".join(lines))
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    session = _load(args.file)
    data = history.save_game(session.game, args.out)
    _emit(args, data, f"exported {len(data['moves'])} moves ({data['result']}) to {args.out}")
    return 0


def _load_game_file(path: str) -> Game:
    """A Game from either an 'export' file or a CLI saved-game (session) file."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        raise ValueError(f"no saved game at {path} — run 'new' or 'export' first") from None
    except json.JSONDecodeError as exc:
        raise ValueError(f"not a JSON file: {path} ({exc})") from None
    if isinstance(data, dict) and data.get("format") == history.EXPORT_FORMAT:
        return history.parse_export(data)
    if isinstance(data, dict) and "game" in data:
        return Game.from_dict(data["game"])
    raise ValueError(f"{path} is neither a game export nor a saved game file")


def cmd_replay(args: argparse.Namespace) -> int:
    source = args.source or args.file
    game = _load_game_file(source)
    moves = game.history
    result = game.status.value + (f" — {game.winner.value} wins" if game.winner else "")
    print(f"replaying {source}: {len(moves)} moves, saved result: {result}")
    replayed = Game()
    print(render_board(replayed.board))
    for index, move in enumerate(moves, start=1):
        try:
            answer = input(f"[enter] move {index}/{len(moves)}: ").strip()
        except EOFError:
            print("\nno more input — replay stopped")
            return 0
        if answer.lower() in ("q", "quit", "exit"):
            print("replay stopped")
            return 0
        try:
            replayed.play(move)
        except ValueError as exc:
            raise ValueError(f"cannot replay {source}: {exc}") from None
        color = Color.BLACK if index % 2 == 1 else Color.RED
        print(f"{index}. {color.value} plays {move.notation()}")
        print(render_board(replayed.board))
    if replayed.winner is not None:
        print(f"result: {replayed.winner.value} wins")
    elif replayed.status is GameStatus.DRAW:
        print("result: draw")
    else:
        print("result: ongoing (game not finished)")
    return 0


def _play_interactive(args: argparse.Namespace) -> int:
    """An interactive game in the terminal: vs the bot, or two players with --two-players."""
    session = Session(
        game=Game(),
        human_color=Color(args.color),
        vs_bot=not args.two_players,
        bot_depth=args.depth,
    )
    game = session.game
    mode = f"bot (depth {session.bot_depth})" if session.vs_bot else "a human on this machine"
    print(
        f"English draughts — you are {session.human_color.value} vs {mode}.\n"
        "Enter moves in notation (e.g. c3-d4, captures c3xe5), 'quit' to stop."
    )
    print(render_board(game.board))
    while game.status is GameStatus.ONGOING:
        if session.vs_bot and game.turn is not session.human_color:
            move = best_move(game, depth=session.bot_depth)
            game.play(move)
            print(f"bot plays {move.notation()}")
        else:
            label = f"{game.turn.value} to move" if not session.vs_bot else "your move"
            text = input(f"{label} (notation, 'quit'): ").strip()
            if text.lower() in ("quit", "exit", "q"):
                print("game stopped.")
                return 0
            try:
                game.play(Move.parse(text))
            except ValueError as exc:
                print(f"rejected: {exc}")
                continue
        print(render_board(game.board))
    if game.status is GameStatus.DRAW:
        print("draw!")
    elif session.vs_bot:
        print("you win!" if game.winner is session.human_color else "bot wins!")
    else:
        print(f"{game.winner.value} wins!")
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
