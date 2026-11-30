// Corner buttons: menu/help popups, sound on/off with a small click sound,
// and the new-game button (which also closes the menu popup).

let soundOn = true;
let audioCtx = null;

// Inline SVG speaker icons (crisp on every platform, unlike emoji).
const ICON_ON =
  '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
  '<path d="M11 5 6 9H3v6h3l5 4z" fill="currentColor" stroke="none"/>' +
  '<path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M18.5 5.5a9 9 0 0 1 0 13"/></svg>';
const ICON_OFF =
  '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
  '<path d="M11 5 6 9H3v6h3l5 4z" fill="currentColor" stroke="none"/>' +
  '<line x1="16" y1="9" x2="22" y2="15"/><line x1="22" y1="9" x2="16" y2="15"/></svg>';

// Short wooden "tok" sound for moves, via WebAudio (no assets).
export function playClick() {
  if (!soundOn) return;
  try {
    audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
    const t = audioCtx.currentTime;
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(240, t);
    osc.frequency.exponentialRampToValueAtTime(120, t + 0.1);
    gain.gain.setValueAtTime(0.18, t);
    gain.gain.exponentialRampToValueAtTime(0.001, t + 0.12);
    osc.connect(gain).connect(audioCtx.destination);
    osc.start(t);
    osc.stop(t + 0.13);
  } catch {
    /* audio not available — stay silent */
  }
}

function togglePopup(id) {
  const el = document.getElementById(id);
  const willOpen = !el.classList.contains('open');
  document.querySelectorAll('.popup.open').forEach((p) => p.classList.remove('open'));
  if (willOpen) el.classList.add('open');
}

export function openGameOver(text) {
  document.getElementById('gameover-result').textContent = text;
  document.getElementById('gameover-popup').classList.add('open');
}

export function closeGameOver() {
  document.getElementById('gameover-popup').classList.remove('open');
}

export function initUi({ onUndo, onNewGame }) {
  document.getElementById('btn-menu').addEventListener('click', () => {
    togglePopup('menu-popup');
    playClick();
  });
  document.getElementById('btn-help').addEventListener('click', () => {
    togglePopup('help-popup');
    playClick();
  });
  document.getElementById('btn-undo').addEventListener('click', () => onUndo());
  const soundBtn = document.getElementById('btn-sound');
  soundBtn.innerHTML = ICON_ON;
  soundBtn.addEventListener('click', () => {
    soundOn = !soundOn;
    soundBtn.innerHTML = soundOn ? ICON_ON : ICON_OFF;
    if (soundOn) playClick();
  });
  // click on the dimmed backdrop closes a popup
  document.querySelectorAll('.popup').forEach((p) => {
    p.addEventListener('click', (e) => {
      if (e.target === p) p.classList.remove('open');
    });
  });
  document.getElementById('new-game').addEventListener('click', () => {
    document.getElementById('menu-popup').classList.remove('open');
    onNewGame();
  });
  document.getElementById('play-again').addEventListener('click', () => {
    closeGameOver();
    onNewGame();
  });
}
