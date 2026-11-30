// Game flow: create games, send moves, trigger the bot, undo, and wire up
// the corner buttons. Click one of your pieces to highlight its legal
// destinations, then click a highlighted square to play the move
// (multi-jumps are sent as one chain).

import { postJson, fetchLegalMoves, squareName, colorOf, notationOf } from './api.js';
import { state } from './state.js';
import { renderAll, renderCoords, setStatus, toActual } from './render.js';
import { initUi, playClick } from './ui.js';

async function refreshMoves() {
  state.legalMoves = await fetchLegalMoves(state.gameId);
}

async function newGame() {
  const humanColor = document.getElementById('color').value;
  const depth = Math.min(
    8,
    Math.max(1, parseInt(document.getElementById('depth').value, 10) || 4)
  );
  state.view = await postJson('/games', {
    human_color: humanColor,
    vs_bot: true,
    bot_depth: depth,
  });
  state.gameId = state.view.id;
  state.selected = null;
  await refreshMoves();
  await maybeBotMove();
  renderAll();
}

// If it is the bot's turn, make it play and refresh.
async function maybeBotMove() {
  if (!state.view || state.view.game.status !== 'ongoing') return;
  if (state.view.vs_bot && state.view.game.turn !== state.view.human_color) {
    setStatus('Bot is thinking…');
    state.view = await postJson(`/games/${state.gameId}/bot`, {});
    playClick();
    await refreshMoves();
  }
}

async function onSquareClick(dispI, dispJ) {
  if (!state.view || state.view.game.status !== 'ongoing') return;
  if (state.view.vs_bot && state.view.game.turn !== state.view.human_color) return; // wait for the bot
  const { row, col } = toActual(dispI, dispJ); // display coords -> board coords
  const name = squareName(row, col);
  if (state.selected) {
    const move = state.legalMoves.find(
      (m) => m.start === state.selected && m.path[m.path.length - 1] === name
    );
    if (move) {
      state.selected = null;
      try {
        state.view = await postJson(`/games/${state.gameId}/moves`, {
          notation: notationOf(move),
        });
        playClick();
        await refreshMoves();
        await maybeBotMove();
      } catch (err) {
        setStatus('Error: ' + err.message);
      }
      renderAll();
      return;
    }
  }
  const piece = state.view.game.board[row][col];
  state.selected = piece !== '.' && colorOf(piece) === state.view.game.turn ? name : null;
  renderAll();
}

// Undo by recreating the game with the same options and replaying the history
// minus the last plies (in a vs-bot game, the bot's reply and the human's
// move are undone together).
async function undoMove() {
  if (!state.view || state.view.game.history.length === 0) {
    setStatus('Nothing to undo');
    return;
  }
  const history = state.view.game.history;
  const plies = state.view.vs_bot && history.length >= 2 ? 2 : 1;
  const keep = history.slice(0, history.length - plies);
  state.view = await postJson('/games', {
    human_color: state.view.human_color,
    vs_bot: state.view.vs_bot,
    bot_depth: state.view.bot_depth,
  });
  state.gameId = state.view.id;
  state.selected = null;
  for (const move of keep) {
    state.view = await postJson(`/games/${state.gameId}/moves`, { notation: notationOf(move) });
  }
  await refreshMoves();
  renderAll();
  playClick();
}

// Expose the click handler for the board cells created in render.js.
window.checkers = { onSquareClick };

initUi({
  onUndo: () => undoMove().catch((err) => setStatus('Error: ' + err.message)),
  onNewGame: () => newGame().catch((err) => setStatus('Error: ' + err.message)),
});

renderCoords();

// Start a game right away so the board shows the starting position on load
// (instead of an empty board with the coordinate labels collapsed).
newGame().catch((err) => setStatus('Error: ' + err.message));
