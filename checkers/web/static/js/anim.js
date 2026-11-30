// Move animation: a clone of the moved piece slides across the board, one
// step per square of the path (so each jump of a multi-jump is visible), and
// captured pieces fade out as they are jumped. Runs on the pre-move board
// (state.prevBoard), before renderAll() draws the final position.

import { parseSquare, colorOf } from './api.js';
import { state, getLastMove } from './state.js';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// actual square name -> display cell (i, j), honoring the board flip
function dispCell(name) {
  const { row, col } = parseSquare(name);
  return state.flip ? { i: 7 - row, j: 7 - col } : { i: row, j: col };
}

function cellAt(i, j) {
  return document.getElementById('board').children[i * 8 + j];
}

export async function animateLastMove() {
  const move = getLastMove();
  if (!move || !state.prevBoard) return;
  const start = parseSquare(move.start);
  const symbol = state.prevBoard[start.row][start.col];
  if (symbol === '.') return;

  state.animating = true;
  const boardEl = document.getElementById('board');
  const slot = document.createElement('span');
  slot.className = 'piece-slot';
  const piece = document.createElement('span');
  piece.className = 'piece ' + colorOf(symbol);
  slot.appendChild(piece);
  const place = (name) => {
    const { i, j } = dispCell(name);
    slot.style.left = j * 12.5 + '%';
    slot.style.top = i * 12.5 + '%';
  };
  place(move.start);
  boardEl.appendChild(slot);

  // hide the piece still sitting on the origin square
  const origin = dispCell(move.start);
  const originPiece = cellAt(origin.i, origin.j)?.querySelector('.piece');
  if (originPiece) originPiece.classList.add('moving-away');

  await sleep(40); // let the clone land on the start square first
  for (let k = 0; k < move.path.length; k++) {
    place(move.path[k]);
    await sleep(180); // slide to the next square (one jump per step)
    if (move.captures[k]) {
      const c = dispCell(move.captures[k]);
      const captured = cellAt(c.i, c.j)?.querySelector('.piece');
      if (captured) captured.classList.add('captured'); // fade out
    }
  }
  slot.remove();
  state.animating = false;
}
