# English Checkers (8×8) in Python

A two-player English draughts (checkers) game on a standard 8×8 board, written in
Python. Humans play through a web UI; AI agents play through an MCP server and a
CLI. A built-in bot can play either side, so humans and agents can face each other.

## Interfaces at a glance

| Player | Interface | How |
|---|---|---|
| Human | Web UI | Browser, served by the HTTP API |
| AI agent | MCP server | MCP tools: new game, get state, play move, list legal moves |
| AI agent / human | CLI | Terminal client talking to the same API (or the engine directly) |

## Game rules (English draughts)

- 8×8 board; play happens on the 32 dark squares only.
- Each side starts with 12 pieces ("men") on the three rows closest to them.
  Black moves first.
- **Men** move one square diagonally forward (toward the opponent).
- **Capture**: a piece jumps over an adjacent enemy piece to the empty square
  immediately beyond it, removing the jumped piece. Men capture diagonally
  forward only (kings capture in all four diagonal directions); the jump must
  land on an empty square.
- **Captures are mandatory**: if any capture is available, the player must make
  a capturing move (they may choose which one if several exist).
- **Multi-jumps**: if the same piece can capture again after a jump, the capture
  sequence must be completed in the same turn. Each jumped piece is captured
  once and cannot be jumped twice.
- **Kings**: a man that reaches the farthest row is crowned king. A king moves and
  captures one square in any of the four diagonal directions (no "flying" kings).
  If a man reaches the king row in the middle of a multi-jump, the turn ends
  there (it does not continue jumping as a king).
- **Win**: a player wins when the opponent has no pieces left or no legal move on
  their turn. The game is a draw if neither side can make progress (e.g. a
  repeated position / move limit — to be fixed in the engine, see roadmap).

## Planned architecture

All game logic lives in one pure-Python engine; every interface (web, MCP, CLI)
is a thin layer on top of it, so rules are implemented and tested exactly once.

```
checkers/
├── engine/          # Pure game logic, no I/O. Board state, move generation,
│                    # mandatory-capture rule, multi-jumps, kinging, win/draw.
├── bot/             # AI player: board evaluation + minimax with alpha-beta
│                    # pruning over engine move generation. Configurable depth.
├── api/             # HTTP API (game sessions in memory, REST-ish JSON endpoints:
│                    # create game, get state, legal moves, play move, resign).
├── web/             # Static web UI (HTML/CSS/JS) served by the API: clickable
│                    # board, legal-move highlighting, status, play vs bot.
├── mcp_server/      # MCP server wrapping the engine/bot as agent-callable tools
│                    # (create_game, get_state, legal_moves, play_move).
├── cli/             # Terminal client: play vs bot or another human, against the
│                    # API or directly on the engine; also a demo/benchmark mode.
└── tests/           # pytest suite: engine rules, bot legality/strength, API
                     # endpoints, MCP tools, CLI smoke tests.
```

Data flow: `web UI / MCP / CLI → API or engine → engine → updated state`.
The bot is just another "player" that picks a move from the engine's legal moves.

## Roadmap (small steps)

1. ~~README with project plan~~ (this commit)
2. Engine: board representation, initial setup, move generation for men/kings
3. Engine: captures, mandatory-capture enforcement, multi-jump sequences
4. Engine: kinging, win/draw detection, full rules test suite (pytest)
5. Bot: evaluation function + minimax with alpha-beta pruning, bot tests
6. API: in-memory game sessions + JSON endpoints (new game, state, move)
7. API tests: endpoint + rules-integration tests
8. Web UI: render board from API state, click-to-move with legal-move hints
9. Web UI: full game loop vs bot (human chooses color/difficulty), status display
10. MCP server: tools wrapping engine+bot (new game, state, legal moves, move)
11. CLI: interactive terminal game vs bot, plus scripted agent play
12. End-to-end: agent-vs-agent via MCP, human-vs-bot via web, CLI smoke tests
13. Polish: draw rule (move limit / repetition), README usage docs, report.md

## Running the server

```bash
uv sync                                  # install dependencies into .venv
uv run uvicorn checkers.api.app:app --reload
```

Then open http://127.0.0.1:8000 — the web UI is served at `/`, and the JSON
API lives under `/games...` (see `checkers/api/routes.py`). Run the tests
with `uv run pytest`.

## Playing via MCP (e.g. from Vibe)

The MCP server (`checkers/mcp_server/server.py`, stdio transport, official
`mcp` Python SDK) exposes the engine as agent-callable tools:
`new_game` (color, vs_bot, bot_depth), `get_state` (includes a text drawing of
the board), `legal_moves`, `play_move` (notation like `c3-d4` / `c3xe5xg7`),
`bot_move`, and the read-only analysis tools `preview_move` (position after a
move plus every capture the opponent could make in reply, multi-jumps
included) and `threats` (hanging pieces and attackable enemy pieces). It
reuses the same engine and in-memory session store as the HTTP API. Run it
directly with `uv run checkers-mcp`.

In this repo it is already registered in the project config
(`.vibe/config.toml`), so once the folder is trusted the tools load
automatically on every Vibe start:

```toml
[[mcp_servers]]
name = "checkers"
transport = "stdio"
command = "uv"
args = ["run", "checkers-mcp"]
```

To register it elsewhere, run from the project root:

```bash
vibe mcp add checkers --transport stdio --command uv --arg run --arg checkers-mcp
```

or add the same `[[mcp_servers]]` block to `~/.vibe/config.toml` (user scope).

In a Vibe session the tools then appear as `mcp_checkers.*` — e.g. "start a
game with `mcp_checkers.new_game` as red against the bot at depth 4, then play
`c3-d4` and let the bot answer with `mcp_checkers.bot_move`".

## CLI

`checkers-cli` (console script, `checkers/cli/main.py`) plays in the terminal
and offers one-shot, file-based commands an agent can drive without
interaction:

```bash
# interactive game in the terminal: vs the bot, or --two-players for two humans
uv run checkers-cli play --color red --depth 4

# one-shot commands on a saved game file (default ./checkers-game.json, --file to change)
uv run checkers-cli new --color black --depth 4   # create + save a game
uv run checkers-cli show                          # board as text + turn/status
uv run checkers-cli moves                         # legal moves as notations
uv run checkers-cli play c3-d4                    # play a move by notation
uv run checkers-cli bot                           # let the bot move
uv run checkers-cli preview c3-d4                 # what-if: position after the move +
                                                  # the opponent's capture replies (read-only)
uv run checkers-cli threats                       # hanging pieces + attackable enemies (read-only)
```

Add `--json` to any one-shot command for machine-readable output. `new`,
`show`, `moves`, `play <notation>` and `bot` all read and write the same JSON
file, so a whole game can be scripted: `new` → `play c3-d4` → `bot` → `show` …

## Agent skill

`.vibe/skills/checkers/SKILL.md` teaches an agent (e.g. Vibe) how to play well:
starting a game via the MCP tools or the CLI, the move notation, the rules
that matter (mandatory captures, completed multi-jumps, forward-only men,
kinging), and basic strategy. Load it with the `skill` tool or `/checkers` in
a trusted session of this project.

## Dev notes

- Python project; tests with `pytest`. No game code yet — this README is the plan.
- The `.vibe/` hook logs agent events into `events/`; keep that directory
  committed (see `AGENTS.md`). Do not add `events/` to `.gitignore`.
- A short `report.md` reflecting on the development process is due at the end
  of the project.
