// Rendering: 3D board (frame coordinates, squares, pieces, highlights), HUD
// status, pieces-left score and move history. The last-move-* classes
// color-code the last played move (yellow start, red captured squares, green
// destination) — keep them in sync with board.css.

import { FILES, squareName, colorOf, notationOf } from './api.js';
import { state, getLastMove } from './state.js';

export function renderAll() {
  renderBoard();
  renderStatus();
  renderScore();
  renderHistory();
}

// Coordinates on the frame: files a..h on the top and bottom edges, ranks
// 8..1 on the left and right edges. Static, so this only runs once.
export function renderCoords() {
  const top = document.getElementById('labels-top');
  const bottom = document.getElementById('labels-bottom');
  const left = document.getElementById('labels-left');
  const right = document.getElementById('labels-right');
  for (const el of [top, bottom, left, right]) el.innerHTML = '';
  const span = (el, text) => {
    const s = document.createElement('span');
    s.textContent = text;
    el.appendChild(s);
  };
  for (const file of FILES) {
    span(top, file);
    span(bottom, file);
  }
  for (let row = 0; row < 8; row++) {
    span(left, String(8 - row));
    span(right, String(8 - row));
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
        // plain disc; kings get the class whose ::after draws the stacked piece
        const isKing = symbol === symbol.toUpperCase();
        const piece = document.createElement('span');
        piece.className = 'piece ' + colorOf(symbol) + (isKing ? ' king' : '');
        cell.appendChild(piece);
      }
      // clicks hit transformed (tilted) squares natively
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
  if (dot) {
    dot.className = 'turn-dot' + (g.status === 'ongoing' ? ' ' + g.turn : '');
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
