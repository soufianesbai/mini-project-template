# Report — English Checkers project

A two-player English draughts game in Python with one pure engine and four thin
interfaces on top of it: a web UI for humans, an MCP server and a CLI for AI
agents, and a built-in bot so anyone can play either side.

## What was built

```
checkers/
├── engine/       # pure game logic: board, move generation, mandatory captures,
│                 # multi-jumps, kinging, win detection, analysis (preview_move,
│                 # threats), history export/replay as JSON
├── bot/          # minimax with alpha-beta pruning over engine moves, depth-configurable
├── api/          # FastAPI: in-memory sessions, REST-ish JSON endpoints
│                 # (create/state/moves/play/bot + read-only preview & threats)
├── web/static/   # vanilla HTML/CSS/JS web UI (no frameworks), served at /
├── mcp_server/   # MCP tools (stdio): new_game, get_state, legal_moves, play_move,
│                 # bot_move, preview_move, threats
├── cli/          # interactive play + one-shot file-based commands (new/show/moves/
│                 # play/bot/preview/threats/export/replay), --json for agents
└── tests/        # 181 pytest tests covering engine, bot, API, MCP, CLI, history
```

Plus `.vibe/` (event-logging hook + checkers agent skill), `events/` (committed
hook logs, per AGENTS.md), and `.github/workflows/ci.yml`.

## How it was developed

Small vertical steps, each with tests, matching the README roadmap:

1. **Engine first** — board representation, move generation, mandatory-capture
   rule, multi-jump chains, kinging (a man reaching the king row mid-jump stops
   there), win detection. Rules tested exhaustively before any interface existed.
2. **Bot** — evaluation + alpha-beta minimax; tests check it only plays legal
   moves and takes obvious captures.
3. **HTTP API** — in-memory `SessionStore` shared by all interfaces; clean JSON
   errors (404 unknown game, 400 bad/illegal move, 409 game over, 422 bad body).
   Read-only analysis endpoints (`GET /games/{id}/threats`,
   `POST /games/{id}/preview`) reuse `engine/analysis.py`.
4. **Web UI** — started as a plain clickable grid, then redesigned twice: a light
   "casual game" theme, then the final look — a 3D-tilted wooden board (CSS
   `perspective` + `rotateX`, wood grain from gradients only), cylinder pieces
   with grooves/rim/shadow, stacked-disc kings, frame coordinates on all four
   edges, round wooden corner buttons (menu/undo/sound/help popups), move
   animations (slide per multi-jump step, capture fades, crowning pop), a
   "bot is thinking" indicator, and an end-of-game popup. The board flips so
   your pieces are always at the bottom; the last-move color coding
   (yellow start / red captured / green destination) was kept throughout.
5. **MCP server + CLI** — the same engine exposed as agent tools and terminal
   commands, including read-only `preview`/`threats` and JSON game
   export/replay (added on the `ci-and-replay` branch).
6. **CI** — GitHub Actions workflow (`uv sync --frozen` + `pytest` on push/PR);
   merged into `main` and green.

## Key decisions

- **One pure engine, thin interfaces.** Rules are implemented and tested once;
  web/MCP/CLI/API all delegate to it. This is what made the analysis tools and
  export/replay cheap to add everywhere at once.
- **Read-only analysis as pure functions** (`preview_move`, `threats` never
  mutate the game), so "what if I play this?" is safe on a live session.
- **Sessions in memory, games serializable** — `session_view`/`session_from_dict`
  let the CLI, MCP, and export/replay share one JSON shape.
- **Vanilla web tech only** — no frameworks; CSS/JS split into small files
  (`style/board/pieces/responsive.css`, `js/{api,state,render,main,anim,ui}.js`
  as ES modules).

## Notable bugs and fixes

- Empty/broken board on load (coordinate labels collapsed into the middle) →
  the UI now auto-starts a game on load and the board keeps `min-height`.
- Mobile right-overflow: the 3D tilt magnifies the near edge under perspective,
  so a board that fits in layout width can still overflow visually → squares are
  sized for the *projected* width (verified ~345px at 390px, ~317px at 360px).
- Sound icon rendered as "muted" → replaced emoji with inline SVG icons.

## Verification

- `uv run pytest` — **181 passed** locally after the merge.
- GitHub Actions run on `main` (head `274f5fa`): **CI / pytest → success**.

## Running it

```bash
uv sync
uv run uvicorn checkers.api.app:app --reload   # web UI at http://127.0.0.1:8000
uv run checkers-mcp                            # MCP server (stdio)
uv run checkers-cli play --color red --depth 4 # terminal game
uv run pytest                                  # tests
```

## Lessons

- Building the engine first with a thorough rules suite paid off: every later
  interface could trust move legality and focus on UX.
- CSS 3D transforms still hit-test correctly for clicks, but perspective
  magnification must be accounted for when sizing — layout width ≠ visual width.
- Keeping interfaces thin meant features like analysis and export/replay landed
  in all of them at once, and merging parallel work (CI + replay) was conflict-free.
