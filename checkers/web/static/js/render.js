// Rendering: board (with coordinates, pieces and highlights), status, history.
// The last-move-* classes color-code the last played move (yellow start, red
// captured squares, green destination) — keep them in sync with board.css.

import { FILES, squareName, colorOf, notationOf } from './api.js';
import { state, getLastMove } from './state.js';

const KING_SVG = `
<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <defs>
    <linearGradient id="crownGold" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#f7dc9a"/>
      <stop offset="1" stop-color="#d9a441"/>
    </linearGradient>
  </defs>
  <path d="M3 17.5 L4.2 8 L8.6 12.6 L12 4.6 L15.4 12.6 L19.8 8 L21 17.5 Z"
        fill="url(#crownGold)" stroke="#7a5410" stroke-width="1" stroke-linejoin="round"/>
  <rect x="3" y="18.4" width="18" height="2.6" rx="1.3"
        fill="url(#crownGold)" stroke="#7a5410" stroke-width="0.8"/>
</svg>`;

export function renderAll() {
  renderBoard();
  renderStatus();
  renderScore();
  renderHistory();
}

// Coordinates around the board: ranks 8..1 on the left, files a..h at the
// bottom. Static, so this only needs to run once.
export function renderCoords() {
  const ranks = document.getElementById('rank-labels');
  const files = document.getElementById('file-labels');
  ranks.innerHTML = '';
  files.innerHTML = '';
  for (let row = 0; row < 8; row++) {
    const span = document.createElement('span');
    span.textContent = String(8 - row);
    ranks.appendChild(span);
  }
  for (const file of FILES) {
    const span = document.createElement('span');
    span.textContent = file;
    files.appendChild(span);
  }
}

function renderBoard() {
  const boardEl = document.getElementById('board');
  boardEl.innerHTML = '';
  const destinations = new Set(
    state.legalMoves
      .filter((m) => m.start === state.selected)
      .map((m) => m.path[m.path.length - 1])
  );
  const lastMove = getLastMove();
  for (let row = 0; row < 8; row++) {
    for (let col = 0; col < 8; col++) {
      const name = squareName(row, col);
      const cell = document.createElement('div');
      cell.className = 'square ' + ((row + col) % 2 === 1 ? 'dark' : 'light');
      cell.title = name;
      if (name === state.selected) cell.classList.add('selected');
      if (destinations.has(name)) cell.classList.add('hint');
      if (lastMove) {
        if (name === lastMove.start) {
          cell.classList.add('last-move-start');
        }
        if (lastMove.path.includes(name)) {
          cell.classList.add('last-move-path');
        }
        if (lastMove.captures && lastMove.captures.includes(name)) {
          cell.classList.add('last-move-capture');
        }
        if (name === lastMove.path[lastMove.path.length - 1]) {
          cell.classList.add('last-move-destination');
        }
      }
      const symbol = state.view ? state.view.game.board[row][col] : '.';
      if (symbol !== '.') {
        const piece = document.createElement('span');
        const isKing = symbol === symbol.toUpperCase();
        piece.className = 'piece ' + colorOf(symbol) + (isKing ? ' king' : '');
        if (isKing) piece.innerHTML = KING_SVG; // gold crown on kings
        cell.appendChild(piece);
      }
      cell.addEventListener('click', () => window.checkers.onSquareClick(row, col));
      boardEl.appendChild(cell);
    }
  }
}

function renderStatus() {
  const g = state.view.game;
  let text;
  if (g.status === 'ongoing') {
    text = g.turn === state.view.human_color ? `Your turn (${g.turn})` : `Bot's turn (${g.turn})`;
  } else if (g.status === 'draw') {
    text = 'Draw!';
  } else {
    text = g.status === `${state.view.human_color}_wins` ? 'You win!' : 'Bot wins!';
  }
  setStatus(text);
  const dot = document.getElementById('turn-dot');
  const label = document.getElementById('turn-label');
  if (dot && label) {
    dot.className = 'turn-dot ' + (g.status === 'ongoing' ? g.turn : '');
    label.textContent = g.status === 'ongoing' ? `${g.turn} to move` : g.status.replace('_', ' ');
  }
}

// Pieces left for each side, counted from the board in the current view.
function renderScore() {
  const blackEl = document.getElementById('score-black');
  const redEl = document.getElementById('score-red');
  if (!blackEl || !redEl) return;
  let black = 0;
  let red = 0;
  if (state.view) {
    for (const row of state.view.game.board) {
      for (const symbol of row) {
        if (symbol === 'b' || symbol === 'B') black++;
        else if (symbol === 'r' || symbol === 'R') red++;
      }
    }
  }
  blackEl.textContent = state.view ? String(black) : '–';
  redEl.textContent = state.view ? String(red) : '–';
}

function renderHistory() {
  const el = document.getElementById('history');
  if (!el) return;
  el.innerHTML = '';
  const history = state.view && state.view.game.history ? state.view.game.history : [];
  if (history.length === 0) {
    const li = document.createElement('li');
    li.className = 'empty';
    li.textContent = 'No moves yet';
    el.appendChild(li);
    return;
  }
  for (const move of history) {
    const li = document.createElement('li');
    li.textContent = notationOf(move);
    el.appendChild(li);
  }
  el.scrollTop = el.scrollHeight;
}

export function setStatus(text) {
  document.getElementById('status').textContent = text;
}
