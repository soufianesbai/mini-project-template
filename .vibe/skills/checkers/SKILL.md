---
name: checkers
description: Load this skill when asked to play English draughts (checkers) in this project — how to start a game and play it via the MCP tools (mcp_checkers.*) or the checkers-cli, the move notation, the rules that matter, and basic strategy.
---

# Playing checkers in this project

English draughts on 8x8, dark squares only. Black moves first. Two ways in:

**MCP tools** (in a Vibe session they are `mcp_checkers.*`):
`new_game(color, vs_bot, bot_depth)` → `legal_moves(game_id)` →
`play_move(game_id, notation)` → `bot_move(game_id)`; `get_state(game_id)`
returns the board as text plus JSON. Read-only analysis tools:
`preview_move(game_id, notation)` shows the position after a move plus every
capture the opponent could make in reply (multi-jumps included) and which of
your pieces those replies take (`lost_pieces`, `safe`); `threats(game_id)`
lists your hanging pieces and the enemy pieces you can capture right now.

**CLI** (one-shot, file-based; add `--json` for machine output):
`uv run checkers-cli new --color red --depth 4`, then `moves`, `play c3-d4`,
`bot`, `show`, plus the read-only `preview c3-d4` and `threats`. Or
`uv run checkers-cli play` for an interactive game.

## Notation

Squares are file+rank (`a1` bottom-left … `h8` top-right). A move is
`from-to` for a quiet move (`c3-d4`), `fromxto` for a capture (`c3xe5`), and
chains with `x` for a multi-jump (`c3xe5xg7`). Send the whole chain in one
move — the engine only accepts completed chains.

## Rules that matter

- **Captures are mandatory**: if any capture exists, quiet moves are illegal.
- **Multi-jumps must be completed**: after a jump, if the same piece can jump
  again, you must continue; each jumped piece is captured once.
- **Men move and capture forward only** (toward the far row). Kings move and
  capture in all four diagonal directions, one square at a time.
- **Kinging**: a man reaching the farthest row becomes a king — if that happens
  mid-multi-jump, the turn ends there.
- You lose when you have no pieces or no legal move on your turn; 40 moves per
  side without a capture or a man move is a draw.

## Think before you move

Before calling `play_move`, analyze — never play a move blind:

1. Call `threats(game_id)`: if any of your pieces are `hanging`, moving
   something else lets the opponent capture for free (captures are
   mandatory, so they will).
2. For every candidate move from `legal_moves(game_id)` (or at least the
   promising ones), call `preview_move(game_id, notation)`. Compare
   `captures` (what you take) against `lost_pieces`/`opponent_captures` (what
   the opponent takes in reply). **Watch for multi-jump replies** — a chain
   like `f4xd6xb8` captures two of your pieces; `safe: true` means no capture
   is available to the opponent at all.
3. Prefer moves with `safe: true`, or where you capture more than you lose;
   a move that looks quiet can walk into a double jump.

## Strategy basics

- **Keep the back row**: a man on your back row blocks the opponent from being
  crowned; don't advance it for nothing.
- **Control the center**: central pieces have more diagonal options and are
  harder to trap.
- **Trade when ahead**: with a material lead, simplify — exchange pieces to
  convert the advantage into a win.
- **Don't leave pieces hanging**: use `threats`/`preview_move` to check
  whether the opponent can capture for free (mandatory capture means they
  will). Prefer moves that are safe or that capture more than they give.
- Watch for multi-jump forks: a move that forces a chain often wins material —
  and the opponent's preview shows their forks before you walk into them.
