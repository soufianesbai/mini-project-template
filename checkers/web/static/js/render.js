// Rendering: 3D board (frame coordinates, squares, pieces, highlights), HUD
// status, pieces-left score and move history. The last-move-* classes
// color-code the last played move (yellow start, red captured squares, green
// destination) — keep them in sync with board.css.
//
// The board is drawn from the human's side: when the human plays black the
// display is flipped so black pieces sit at the bottom (near the player).

import { FILES, squareName, parseSquare, colorOf, notationOf } from './api.js';
import { state, getLastMove } from './state.js';

// True when the display must be flipped (human plays black, whose pieces sit
// on rows 0-2 of the board array, i.e. at the bottom once flipped).
export function flipped() {
  return !state.view || state.view.human_color === 'black';
}

// Display (i, j) -> actual board (row, col).
export function toActual(i, j) {
  return flipped() ? { row: 7 - i, col: 7 - j } : { row: i, col: j };
}

export function renderAll() {
  state.flip = flipped();
  renderCoords();
  renderBoard();
  renderStatus();
  renderScore();
  renderHistory();
}

// Coordinates on the frame: files on the top/bottom edges, ranks on the
// left/right edges — reversed when the board is flipped, so they always
// match the squares next to them.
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
  const flip = flipped();
  const files = flip ? [...FILES].reverse() : [...FILES];
  for (const file of files) {
    span(top, file);
    span(bottom, file);
  }
  for (let i = 0; i < 8; i++) {
    const rank = String(flip ? i + 1 : 8 - i);
    span(left, rank);
    span(right, rank);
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
  // detect a fresh crowning: the destination is now a king but the origin was a man
  let crownedSquare = null;
  if (lastMove && state.prevBoard && state.view) {
    const s = parseSquare(lastMove.start);
    const d = parseSquare(lastMove.path[lastMove.path.length - 1]);
    const before = state.prevBoard[s.row][s.col];
    const now = state.view.game.board[d.row][d.col];
    if (before !== '.' && before === before.toLowerCase() && now === now.toUpperCase()) {
      crownedSquare = squareName(d.row, d.col);
    }
  }
  for (let i = 0; i < 8; i++) {
    for (let j = 0; j < 8; j++) {
      const { row, col } = toActual(i, j);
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
        if (isKing && name === crownedSquare) piece.classList.add('just-crowned');
        cell.appendChild(piece);
      }
      // clicks hit transformed (tilted) squares natively; pass display coords
      cell.addEventListener('click', () => window.checkers.onSquareClick(i, j));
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
  // "bot is thinking" indicator in the HUD
  const hud = document.querySelector('.hud');
  if (hud) {
    hud.classList.toggle(
      'thinking',
      g.status === 'ongoing' && state.view.vs_bot && g.turn !== state.view.human_color
    );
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
