// API client and square helpers for the web UI.

export const FILES = 'abcdefgh';

export function squareName(row, col) {
  return FILES[col] + (8 - row);
}

export function parseSquare(name) {
  const col = FILES.indexOf(name[0]);
  const row = 8 - parseInt(name[1], 10);
  return { row, col };
}

export function colorOf(symbol) {
  return symbol === 'r' || symbol === 'R' ? 'red' : 'black';
}

export function notationOf(move) {
  const sep = move.captures.length > 0 ? 'x' : '-';
  return [move.start, ...move.path].join(sep);
}

export async function api(path, options = {}) {
  const resp = await fetch(path, options);
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.detail || resp.statusText);
  return data;
}

export async function postJson(path, body) {
  return api(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

export async function fetchLegalMoves(gameId) {
  const data = await api(`/games/${gameId}/moves`);
  return data.moves;
}
