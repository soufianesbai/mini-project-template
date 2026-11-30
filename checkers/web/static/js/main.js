// Game flow: create games, send moves, trigger the bot, wire up the controls.
// Click one of your pieces to highlight its legal destinations, then click a
// highlighted square to play the move (multi-jumps are sent as one chain).

import { postJson, fetchLegalMoves, squareName, colorOf, notationOf } from './api.js';
import { state } from './state.js';
import { renderAll, renderCoords, setStatus } from './render.js';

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
    await refreshMoves();
  }
}

async function onSquareClick(row, col) {
  if (!state.view || state.view.game.status !== 'ongoing') return;
  if (state.view.vs_bot && state.view.game.turn !== state.view.human_color) return; // wait for the bot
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

// Expose the click handler for the board cells created in render.js.
window.checkers = { onSquareClick };

document.getElementById('new-game').addEventListener('click', () => {
  newGame().catch((err) => setStatus('Error: ' + err.message));
});

renderCoords();

// Start a game right away so the board shows the starting position on load
// (instead of an empty board with the file labels collapsed in the middle).
newGame().catch((err) => setStatus('Error: ' + err.message));
