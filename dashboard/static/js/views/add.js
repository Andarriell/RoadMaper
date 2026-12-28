import { field, h, region, toast, toggle } from '../dom.js';
import { attempt, call } from '../api.js';
import { catalog } from '../store.js';
import { cover, STEPS_HINT, textToSteps } from './live.js';

let zones = null;
let draft = null;
let owned = [];
let library = null;
let results = { state: 'idle', items: [] };
let timer = 0;

export async function enter(main, wanted) {
  draft = { game: null, type: null, name: '', modules: null, steps: '', counters: '', copy: '', live: true };
  results = { state: 'idle', items: [] };
  zones = Object.fromEntries(['game', 'type', 'details'].map(k => [k, h('section', {})]));
  main.append(h('div', { class: 'narrow' },
    h('div', { class: 'page-head' }, h('h1', {}, 'Ajouter un run')),
    zones.game, zones.type, zones.details));
  owned = await call('/api/games').catch(() => []);
  if (!zones) return;
  if (wanted) {
    const known = owned.find(r => r.game === wanted);
    choose({ name: wanted, cover: known?.cover, appid: known?.steam_appid });
    if (!known) findCover(wanted);
  }
  render();
}

export function leave() { zones = null; clearTimeout(timer); }

function render() {
  if (!zones) return;
  region(zones.game, null, gameStep, true);
  region(zones.type, null, () => draft.game && typeStep(), true);
  region(zones.details, null, () => draft.game && draft.type && detailStep(), true);
}

// ── Le jeu ──────────────────────────────────────────────────────────────────

function choose(game) {
  draft.game = game;
  const source = owned.find(r => r.game === game.name && r.steps.length);
  draft.copy = source ? source.file : '';
}

async function findCover(name) {
  const found = await call(`/api/twitch/categories?q=${encodeURIComponent(name)}`).catch(() => []);
  const exact = found.find(g => g.name === name);
  if (exact && zones && draft.game?.name === name) { draft.game.cover = exact.cover; render(); }
}

function gameStep() {
  if (draft.game) {
    return h('div', { class: 'picked' }, cover(draft.game),
      h('div', {}, h('h2', {}, draft.game.name),
        h('button', { class: 'link', type: 'button', onclick: () => { draft.game = null; draft.type = null; render(); } }, 'Changer de jeu')));
  }
  const listing = h('div', { class: 'results' });
  const input = h('input', { type: 'search', placeholder: 'Nom du jeu…', autocomplete: 'off', oninput: () => search(input.value, listing) });
  const form = h('form', { onsubmit: e => { e.preventDefault(); if (input.value.trim()) pick({ name: input.value.trim() }); } },
    field('Quel jeu ?', input, 'Prends le nom proposé par Twitch : le bot chargera ce run tout seul quand tu changeras de catégorie.'));
  setTimeout(() => input.focus(), 0);
  return [form, listing, h('div', { class: 'row' }, h('button', { class: 'btn', type: 'button', onclick: e => loadLibrary(e.target, listing, input) }, 'Chercher dans ma bibliothèque Steam'))];
}

function pick(game) { choose(game); render(); }

function search(text, listing) {
  clearTimeout(timer);
  const query = text.trim();
  if (library) { drawLibrary(listing, query); return; }
  if (query.length < 2) { listing.replaceChildren(); return; }
  timer = setTimeout(async () => {
    let note = null;
    try {
      results.items = await call(`/api/twitch/categories?q=${encodeURIComponent(query)}`);
    } catch (e) {
      results.items = [];
      note = h('p', { class: 'hint' }, `${e.message} Tu peux quand même écrire le nom toi-même.`);
    }
    const exact = results.items.some(g => g.name.toLowerCase() === query.toLowerCase());
    listing.replaceChildren(...[
      note,
      ...results.items.map(g => gameButton(g.name, g.cover, () => pick(g))),
      !exact && h('button', { class: 'btn', type: 'button', onclick: () => pick({ name: query }) }, `Utiliser « ${query} »`),
    ].filter(Boolean));
  }, 300);
}

function gameButton(name, image, onclick, hint) {
  return h('button', { class: 'result', type: 'button', onclick },
    cover({ cover: image }) || h('span', { class: 'cover blank' }, name[0]), h('span', {}, name, hint && h('small', {}, hint)));
}

async function loadLibrary(button, listing, input) {
  button.disabled = true;
  library = await attempt(() => call('/api/steam/library'));
  button.disabled = false;
  if (library) { button.remove(); drawLibrary(listing, input.value.trim()); }
}

function drawLibrary(listing, query) {
  const match = library.filter(g => g.name.toLowerCase().includes(query.toLowerCase())).slice(0, 24);
  listing.replaceChildren(...match.map(g => gameButton(g.name,
    `https://cdn.cloudflare.steamstatic.com/steam/apps/${g.appid}/library_600x900.jpg`,
    () => pick({ name: g.name, appid: g.appid }), `${Math.round(g.playtime_forever / 60)} h de jeu`)));
  if (!match.length) listing.append(h('p', { class: 'hint' }, 'Aucun jeu de ta bibliothèque ne correspond.'));
}

// ── Le type de run ──────────────────────────────────────────────────────────

function typeStep() {
  return h('fieldset', { class: 'types' }, h('legend', {}, 'Quel type de run ?'),
    Object.entries(catalog.run_types).map(([key, type]) => h('label', { class: 'type' },
      h('input', {
        type: 'radio', name: 'type', checked: draft.type === key, onchange: () => {
          draft.type = key;
          draft.modules = new Set(type.modules);
          region(zones.details, null, detailStep, true);
          zones.details.scrollIntoView({ block: 'nearest' });
        },
      }),
      h('span', {}, h('strong', {}, type.label), type.desc))));
}

// ── Les détails ─────────────────────────────────────────────────────────────

function detailStep() {
  const type = catalog.run_types[draft.type];
  const name = h('input', { type: 'text', maxLength: 60, value: draft.name, placeholder: draft.type === 'speedrun' ? 'Any %, 100 %…' : type.label, oninput: e => { draft.name = e.target.value; } });
  const sources = owned.filter(r => r.game === draft.game.name && r.steps.length);
  const has = m => draft.modules.has(m);
  const steps = h('textarea', { rows: 7, value: draft.steps, placeholder: 'Manoir des Baker\n! Jack Baker\nVieille maison\n> Fin', oninput: e => { draft.steps = e.target.value; } });
  const counters = h('textarea', { rows: 3, value: draft.counters, placeholder: 'Boss 22\nArtefacts 27', oninput: e => { draft.counters = e.target.value; } });
  return h('form', { onsubmit: create },
    field('Nom de ce run', name, 'Facultatif. Utile si tu fais plusieurs runs du même type.'),
    h('details', { open: draft.type === 'libre' }, h('summary', {}, "Ce qui s'affiche"),
      Object.entries(catalog.modules).map(([key, label]) => toggle(label, has(key), v => {
        draft.modules[v ? 'add' : 'delete'](key);
        region(zones.details, null, detailStep, true);
        zones.details.querySelector('details').open = true;
      }))),
    has('steps') && sources.length > 0 && field('Étapes', h('select', { onchange: e => { draft.copy = e.target.value; region(zones.details, null, detailStep, true); } },
      sources.map(r => h('option', { value: r.file, selected: draft.copy === r.file }, `Reprendre celles de « ${r.run.name} » (${r.steps.length})`)),
      h('option', { value: '', selected: !draft.copy }, 'En écrire de nouvelles'))),
    has('steps') && !draft.copy && field(sources.length ? 'Nouvelles étapes' : 'Étapes', steps, `${STEPS_HINT} Tu pourras aussi le faire plus tard.`),
    has('collectibles') && !draft.copy && field('Compteurs', counters, 'Un par ligne, avec le total à atteindre.'),
    has('checklist') && !draft.game.appid && h('p', { class: 'hint' }, 'Pour récupérer les succès, choisis le jeu dans ta bibliothèque Steam plutôt que par son nom.'),
    toggle('Passer ce run en direct tout de suite', draft.live, v => { draft.live = v; }),
    h('div', { class: 'row' }, h('button', { class: 'btn primary big', type: 'submit' }, 'Créer le run')));
}

function parseCounters(text) {
  return text.split('\n').map(l => l.trim()).filter(Boolean).map(line => {
    const m = line.match(/^(.+?)[\s:]+(\d+)$/);
    if (!m) throw new Error(`Compteur « ${line} » : écris le nom puis le total, par exemple « Boss 22 ».`);
    return { label: m[1].trim(), total: Number(m[2]) };
  });
}

async function create(event) {
  event.preventDefault();
  const button = event.target.querySelector('[type=submit]');
  button.disabled = true;
  const result = await attempt(() => call('/api/games', 'POST', {
    game: draft.game.name, cover: draft.game.cover || null, steam_appid: draft.game.appid || null,
    run_type: draft.type, name: draft.name, modules: [...draft.modules],
    copy_from: draft.modules.has('steps') && draft.copy ? draft.copy : null,
    steps: draft.modules.has('steps') ? textToSteps(draft.steps) : [],
    collectibles: draft.modules.has('collectibles') ? parseCounters(draft.counters) : [],
    live: draft.live,
  }));
  button.disabled = false;
  if (!result) return;
  toast(result.warning || 'Run créé', result.warning ? 'error' : '');
  location.hash = draft.live ? '#direct' : '#jeux';
}
