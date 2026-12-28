import { h, region } from '../dom.js';
import { call } from '../api.js';
import { route } from '../route.js';
import { formatMs } from '../time.js';
import { catalog } from '../store.js';
import { cover, goLive, removeSheet } from './live.js';

let zone = null;
let list = null;
let busy = false;

export function enter(main) {
  zone = h('div', { class: 'library' });
  main.append(h('div', { class: 'page-head' },
    h('h1', {}, 'Mes jeux'),
    h('a', { class: 'btn primary', href: '#ajouter' }, 'Ajouter un jeu')), zone);
  list = null;
  draw();
}

export function leave() { zone = null; }

export async function draw() {
  if (busy) return;
  busy = true;
  const fresh = await call('/api/games').catch(() => null);
  busy = false;
  if (!zone || !fresh) return;
  list = fresh;
  region(zone, list, render);
}

function render() {
  if (!list.length) {
    return h('div', { class: 'empty' }, h('p', {}, "Ta bibliothèque est vide. Ajoute le jeu que tu streames en ce moment, avec le type de run que tu veux faire."),
      h('a', { class: 'btn primary big', href: '#ajouter' }, 'Ajouter mon premier jeu'));
  }
  const byGame = Map.groupBy ? Map.groupBy(list, r => r.game) : group(list);
  const liveFirst = runs => runs.some(r => r.live) ? 0 : 1;
  return [...byGame.entries()].sort((a, b) => liveFirst(a[1]) - liveFirst(b[1]) || a[0].localeCompare(b[0], 'fr')).map(([game, runs]) => {
    // Le jeu ouvre son run en direct, sinon le premier de la liste.
    const href = sheetLink(runs.find(r => r.live) || runs[0]);
    return h('section', { class: 'game' },
      // Même destination que le nom du jeu : hors du parcours au clavier.
      h('a', { class: 'game-cover', href, tabIndex: -1, 'aria-hidden': 'true' },
        cover(runs.find(r => r.cover) || {}) || h('div', { class: 'cover blank' }, game[0])),
      h('div', { class: 'game-body' },
        h('div', { class: 'section-head' }, h('h2', {}, h('a', { class: 'game-name', href }, game)),
          h('a', { class: 'btn small quiet', href: `#ajouter/${encodeURIComponent(game)}` }, 'Nouveau run')),
        h('ul', { class: 'runs' }, runs.map(runRow))));
  });
}

const sheetLink = r => r.live ? '#direct' : `#direct/${r.file}`;

function runRow(r) {
  const facts = [
    r.modules.chrono ? (r.best ? `record ${formatMs(r.best)}` : 'pas encore de record') : r.progress.total > 0 && `${r.progress.done} sur ${r.progress.total} ${r.progress.unit}`,
    r.modules.death && `${r.deaths} ${r.deaths > 1 ? 'morts' : 'mort'}`,
    r.modules.attempts && `${r.attempts} ${r.attempts > 1 ? 'essais' : 'essai'}`,
  ].filter(Boolean).join(', ');
  return h('li', { class: r.live ? 'live' : '' },
    h('a', { class: 'run-name', href: sheetLink(r) }, r.run.name,
      r.run.name !== catalog.run_types[r.run.type].label && r.run.type !== 'libre' && h('small', {}, catalog.run_types[r.run.type].label)),
    h('div', { class: 'run-route' }, r.modules.steps && r.steps.length
      ? route(r.steps, r.current_step, { small: true })
      : r.progress.total > 0 && h('div', { class: 'bar' }, h('span', { style: { width: `${r.progress.pct}%` } }))),
    h('p', { class: 'run-facts' }, facts),
    h('div', { class: 'run-action' }, r.live ? h('span', { class: 'on-air' }, 'En direct')
      : r.run.status === 'termine' ? h('span', { class: 'finished' }, `Terminé le ${r.run.finished}`)
        : h('button', { class: 'btn small', type: 'button', onclick: async () => { await goLive(r.file); draw(); } }, 'Passer en direct'),
    h('a', { class: 'btn small', href: sheetLink(r), 'aria-label': `Voir la fiche ${r.game}, ${r.run.name}` }, 'Voir la fiche'),
    h('button', { class: 'link', type: 'button', 'aria-label': `Supprimer la fiche ${r.game}, ${r.run.name}`, onclick: () => removeSheet(r, draw) }, 'Supprimer')));
}

function group(runs) {
  const map = new Map();
  runs.forEach(r => map.set(r.game, [...(map.get(r.game) || []), r]));
  return map;
}
