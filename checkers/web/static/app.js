// Web UI client: fetch game state from the API, render the board, send moves.
// Click one of your pieces to highlight its legal destinations, then click a
// highlighted square to play the move (multi-jumps are sent as one chain).

const FILES = 'abcdefgh';
let gameId = null;
let view = null; // last session view from the API
let legalMoves = []; // legal moves for the side to move (move dicts)
let selected = null; // selected square name, e.g. "c3"

function squareName(row, col) {
  return FILES[col] + (8 - row);
}

function parseSquare(name) {
  const col = FILES.indexOf(name[0]);
  const row = 8 - parseInt(name[1], 10);
  return { row, col };
}

function colorOf(symbol) {
  return symbol === 'r' || symbol === 'R' ? 'red' : 'black';
}

async function api(path, options = {}) {
  const resp = await fetch(path, options);
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.detail || resp.statusText);
  return data;
}

async function postJson(path, body) {
  return api(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

async function refreshMoves() {
  const data = await api(`/games/${gameId}/moves`);
  legalMoves = data.moves;
}

async function newGame() {
  const humanColor = document.getElementById('color').value;
  const depth = Math.min(8, Math.max(1, parseInt(document.getElementById('depth').value, 10) || 4));
  view = await postJson('/games', { human_color: humanColor, vs_bot: true, bot_depth: depth });
  gameId = view.id;
  selected = null;
  await refreshMoves();
  await maybeBotMove();
  render();
}

// If it is the bot's turn, make it play and refresh.
async function maybeBotMove() {
  if (!view || view.game.status !== 'ongoing') return;
  if (view.vs_bot && view.game.turn !== view.human_color) {
    setStatus('Bot is thinking…');
    view = await postJson(`/games/${gameId}/bot`, {});
    await refreshMoves();
  }
}

function notationOf(move) {
  const sep = move.captures.length > 0 ? 'x' : '-';
  return [move.start, ...move.path].join(sep);
}

async function onSquareClick(row, col) {
  if (!view || view.game.status !== 'ongoing') return;
  if (view.vs_bot && view.game.turn !== view.human_color) return; // wait for the bot
  const name = squareName(row, col);
  if (selected) {
    const move = legalMoves.find(
      (m) => m.start === selected && m.path[m.path.length - 1] === name
    );
    if (move) {
      selected = null;
      try {
        view = await postJson(`/games/${gameId}/moves`, { notation: notationOf(move) });
        await refreshMoves();
        await maybeBotMove();
      } catch (err) {
        setStatus('Error: ' + err.message);
      }
      render();
      return;
    }
  }
  const piece = view.game.board[row][col];
  selected = piece !== '.' && colorOf(piece) === view.game.turn ? name : null;
  render();
}

function render() {
  renderBoard();
  renderStatus();
}

function getLastMove() {
  if (!view || !view.game.history || view.game.history.length === 0) return null;
  return view.game.history[view.game.history.length - 1];
}

function renderBoard() {
  const boardEl = document.getElementById('board');
  boardEl.innerHTML = '';
  const destinations = new Set(
    legalMoves.filter((m) => m.start === selected).map((m) => m.path[m.path.length - 1])
  );
  const lastMove = getLastMove();
  for (let row = 0; row < 8; row++) {
    for (let col = 0; col < 8; col++) {
      const name = squareName(row, col);
      const cell = document.createElement('div');
      cell.className = 'square ' + ((row + col) % 2 === 1 ? 'dark' : 'light');
      cell.title = name;
      if (name === selected) cell.classList.add('selected');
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
      const symbol = view ? view.game.board[row][col] : '.';
      if (symbol !== '.') {
        const piece = document.createElement('span');
        const isKing = symbol === symbol.toUpperCase();
        piece.className = 'piece ' + colorOf(symbol) + (isKing ? ' king' : '');
        piece.textContent = isKing ? '♛' : '●';
        cell.appendChild(piece);
      }
      cell.addEventListener('click', () => onSquareClick(row, col));
      boardEl.appendChild(cell);
    }
  }
}

function renderStatus() {
  const g = view.game;
  let text;
  if (g.status === 'ongoing') {
    text = g.turn === view.human_color ? `Your turn (${g.turn})` : `Bot's turn (${g.turn})`;
  } else if (g.status === 'draw') {
    text = 'Draw!';
  } else {
    text = g.status === `${view.human_color}_wins` ? 'You win!' : 'Bot wins!';
  }
  setStatus(text);
}

function setStatus(text) {
  document.getElementById('status').textContent = text;
}

document.getElementById('new-game').addEventListener('click', () => {
  newGame().catch((err) => setStatus('Error: ' + err.message));
});
