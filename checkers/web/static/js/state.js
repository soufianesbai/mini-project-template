// Shared UI state for the web UI, plus small derived helpers.

export const state = {
  gameId: null,
  view: null, // last session view from the API
  legalMoves: [], // legal moves for the side to move (move dicts)
  selected: null, // selected square name, e.g. "c3"
};

export function getLastMove() {
  if (!state.view || !state.view.game.history || state.view.game.history.length === 0) {
    return null;
  }
  return state.view.game.history[state.view.game.history.length - 1];
}
