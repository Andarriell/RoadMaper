import { h } from './dom.js';
import { route } from './route.js';
import { applyTheme } from './theme.js';
import { chronoElapsed, drawTime, formatDelta, formatMs, formatTimer, syncClock } from './time.js';

const root = document.getElementById('overlay');
const params = new URLSearchParams(location.search);
const query = `key=${encodeURIComponent(params.get('key') || '')}${params.has('demo') ? '&demo=1' : ''}`;
let state = null;
let drawn = '';

async function refresh() {
  try {
    const response = await fetch(`/api/overlay?${query}`);
    if (!response.ok) return;
    state = await response.json();
    syncClock(state.now);
    const { now, ...rest } = state;
    const fingerprint = JSON.stringify(rest);
    if (fingerprint === drawn) return;
    drawn = fingerprint;
    applyTheme(state.theme);
    draw();
  } catch { /* dashboard en cours de redémarrage : on garde le dernier affichage */ }
}

function draw() {
  const { run, overlay: o, timer, labels } = state;
  document.documentElement.style.setProperty('--scale', o.scale / 100);
  document.documentElement.style.setProperty('--opacity', `${o.opacity}%`);
  root.className = o.layout;
  const on = Object.fromEntries(Object.keys(o.parts).map(k => [k, run && o.parts[k]]));
  if (!run) { root.replaceChildren(...[o.parts.timer && timer > 0 && box('timer', formatTimer(timer), labels.norage)].filter(Boolean)); return; }
  const m = run.modules, step = run.steps[run.current_step], hasSteps = m.steps && run.steps.length > 0;
  const c = run.chrono;
  root.replaceChildren(...[
    on.title && h('div', { class: 'title' }, h('strong', {}, run.game), h('span', {}, run.name)),
    on.nightmare && run.nightmare && h('p', { class: 'nightmare' }, labels.nightmare),
    (on.route || on.step) && hasSteps && h('div', { class: 'path' },
      on.step && h('p', { class: `step ${step?.type || 'ending'}` }, step ? step.name : 'Terminé'),
      on.route && (o.layout === 'colonne' ? splits(run) : route(run.steps, run.current_step))),
    on.chrono && m.chrono && h('div', { class: `box chrono ${c.state}` }, h('b', { id: 'chrono' }), c.best && h('span', {}, `record ${formatMs(c.best.total)}`)),
    on.deaths && m.death && box('deaths', run.deaths, run.deaths > 1 ? 'morts' : 'mort'),
    on.counters && m.collectibles && Object.values(run.collectibles).map(k => box('counter', `${k.current}/${k.total}`, k.label)),
    on.attempts && m.attempts && box('attempts', Math.max(1, run.attempts.count), 'essai'),
    on.timer && timer > 0 && box('timer', formatTimer(timer), labels.norage),
  ].flat().filter(Boolean));
}

const box = (kind, value, label) => h('div', { class: `box ${kind}` }, h('b', {}, value), h('span', {}, label));

// En colonne : les étapes autour de l'étape en cours, avec les temps.
function splits(run) {
  const size = 9, c = run.chrono, best = c.best?.splits || [];
  const start = Math.max(0, Math.min(run.current_step - 4, run.steps.length - size));
  return h('ol', { class: 'splits' }, run.steps.slice(start, start + size).map((s, j) => {
    const i = start + j, split = c.splits[i], delta = split !== undefined && best[i] !== undefined ? split - best[i] : null;
    return h('li', { class: `${s.type} ${i < run.current_step ? 'done' : i === run.current_step ? 'here' : ''}` },
      h('span', { class: 'mark' }), h('span', { class: 'name' }, s.name),
      run.modules.chrono && (delta !== null
        ? h('span', { class: delta <= 0 ? 'ahead' : 'behind' }, formatDelta(delta))
        : h('span', {}, formatMs(split ?? best[i]))));
  }));
}

function tick() {
  const el = document.getElementById('chrono');
  if (el && state?.run) drawTime(el, formatMs(chronoElapsed(state.run.chrono), true));
  requestAnimationFrame(tick);
}

refresh();
setInterval(refresh, 1000);
tick();
