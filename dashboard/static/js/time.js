export function formatMs(ms, tenths = false) {
  if (ms === null || ms === undefined) return '–';
  const s = Math.floor(ms / 1000);
  const parts = s >= 3600
    ? [Math.floor(s / 3600), pad(Math.floor(s / 60) % 60), pad(s % 60)]
    : [Math.floor(s / 60), pad(s % 60)];
  return parts.join(':') + (tenths ? `.${Math.floor(ms % 1000 / 100)}` : '');
}

const pad = n => String(n).padStart(2, '0');

export function formatDelta(ms) {
  const abs = Math.abs(ms);
  const text = abs < 60000 ? (abs / 1000).toFixed(1) : formatMs(abs);
  return (ms < 0 ? '−' : '+') + text;
}

export function formatTimer(seconds) {
  return `${pad(Math.floor(seconds / 60))}:${pad(seconds % 60)}`;
}

// Écart entre l'horloge du serveur et celle de la page, pour que le chrono
// affiché soit exactement celui qui sera enregistré.
let offset = 0;
export function syncClock(serverNow) { offset = serverNow - Date.now(); }

export function chronoElapsed(c) {
  if (c.state === 'running') return Math.max(0, c.elapsed + Date.now() + offset - c.started_at);
  if (c.state === 'finished' && c.splits.length) return c.splits.at(-1);
  return c.elapsed;
}

// Chaque chiffre occupe la largeur d'un « 0 » : le chrono ne tremble pas, même
// avec une police choisie par le streamer qui n'a pas de chiffres fixes.
export function drawTime(el, text) {
  if (el.children.length !== text.length) {
    el.replaceChildren(...[...text].map(() => document.createElement('span')));
  }
  [...text].forEach((c, i) => {
    const span = el.children[i];
    if (span.textContent !== c) {
      span.textContent = c;
      span.className = c >= '0' && c <= '9' ? 'digit' : 'sep';
    }
  });
}
