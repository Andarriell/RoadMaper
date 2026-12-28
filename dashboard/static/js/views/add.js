import { field, h, region, toast, toggle } from '../dom.js';
import { attempt, call } from '../api.js';
import { catalog } from '../store.js';
import { stepEditor } from '../step_editor.js';
import { pickSteamGame, plain, steamCover, steamGames } from '../steam_search.js';
import { cover } from './live.js';

let zones = null;
let draft = null;
let owned = [];
let library = null; // null : on cherche sur Twitch, sinon dans ces jeux Steam
let results = { state: 'idle', items: [] };
let timer = 0;

export async function enter(main, wanted) {
  draft = { game: null, type: null, name: '', modules: null, steps: stepEditor(), counters: [], copy: '', live: true };
  results = { state: 'idle', items: [] };
  library = null;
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
  if (!game.appid) findOnSteam(game);
}

// Même nom sur Steam : le jeu est proposé tout seul, pour ses succès. En cas de
// doute, c'est au streamer de choisir.
async function findOnSteam(game) {
  const found = await steamGames(game.name).catch(() => []);
  const exact = found.find(g => plain(g.name) === plain(game.name));
  if (!exact || !zones || draft.game !== game || game.appid || game.noSteam) return;
  linkSteam(game, exact);
}

function linkSteam(game, found) {
  Object.assign(game, { appid: found.appid, steamName: found.name, noSteam: false });
  const place = document.getElementById('lien-steam');
  if (place) region(place, null, steamLink, true);
}

function steamLink() {
  const { game } = draft;
  const pick = label => h('button', { class: 'link', type: 'button', onclick: () => pickSteamGame(game.name, g => linkSteam(game, g)) }, label);
  if (!game.appid) return h('p', { class: 'hint' }, 'Les succès viennent de Steam, sans compte à relier. ', pick('Trouver le jeu sur Steam'));
  return h('p', { class: 'hint' }, `Succès pris sur Steam : ${game.steamName || game.name}. `, pick('Changer'), ' ',
    h('button', { class: 'link', type: 'button', onclick: () => { Object.assign(game, { appid: null, noSteam: true }); region(document.getElementById('lien-steam'), null, steamLink, true); } }, 'Ne pas les prendre'));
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
  const listing = h('div', { class: 'results' }), source = h('div', { class: 'row library' });
  const input = h('input', { type: 'search', placeholder: 'Nom du jeu…', autocomplete: 'off', oninput: () => search(input.value, listing) });
  const form = h('form', { onsubmit: e => { e.preventDefault(); if (input.value.trim()) pick({ name: input.value.trim() }); } },
    field('Quel jeu ?', input, 'Prends le nom proposé par Twitch : le bot chargera ce run tout seul quand tu changeras de catégorie.'));
  setTimeout(() => input.focus(), 0);
  drawSource(source, listing, input);
  if (library) drawLibrary(listing, '');
  return [form, source, listing];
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
    if (library) return; // la bibliothèque Steam a été ouverte entre-temps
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

// La bibliothèque est relue à chaque ouverture ; « Actualiser » sert à un jeu
// acheté pendant qu'elle est affichée.
function drawSource(source, listing, input) {
  const load = label => h('button', { class: 'btn', type: 'button', onclick: e => loadLibrary(e.target, source, listing, input) }, label);
  source.replaceChildren(...(library ? [
    h('p', {}, `${library.length} ${library.length > 1 ? 'jeux' : 'jeu'} dans ta bibliothèque Steam`),
    load('Actualiser'),
    h('button', { class: 'link', type: 'button', onclick: () => { library = null; drawSource(source, listing, input); search(input.value, listing); input.focus(); } }, 'Chercher sur Twitch'),
  ] : [load('Chercher dans ma bibliothèque Steam')]));
}

async function loadLibrary(button, source, listing, input) {
  button.disabled = true;
  const games = await attempt(() => call('/api/steam/library'));
  button.disabled = false;
  if (!games || !source.isConnected) return;
  clearTimeout(timer); // une recherche Twitch en attente remplacerait la liste
  const known = library && new Set(library.map(g => g.appid));
  const fresh = known ? games.filter(g => !known.has(g.appid)) : [];
  // Les nouveaux d'abord : jamais lancés, ils seraient sinon tout en bas.
  library = [...fresh.map(g => ({ ...g, fresh: true })), ...games.filter(g => !fresh.includes(g))];
  if (known) toast(fresh.length ? `Nouveau : ${fresh.map(g => g.name).join(', ')}` : 'Aucun nouveau jeu');
  drawSource(source, listing, input);
  drawLibrary(listing, input.value);
}

function drawLibrary(listing, query) {
  const wanted = plain(query);
  const match = library.filter(g => plain(g.name).includes(wanted));
  listing.replaceChildren(...match.map(g => gameButton(g.name,
    steamCover(g.appid),
    () => pick({ name: g.name, appid: g.appid }), g.fresh ? 'Nouveau' : playtime(g.playtime_forever))));
  if (!match.length) listing.append(h('p', { class: 'hint' }, 'Aucun jeu de ta bibliothèque ne correspond.'));
}

const playtime = minutes => (!minutes ? 'Jamais lancé' : minutes < 60 ? 'Moins d’une heure de jeu' : `${Math.round(minutes / 60)} h de jeu`);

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
      h('option', { value: '', selected: !draft.copy }, 'En créer de nouvelles'))),
    has('steps') && !draft.copy && h('div', { class: 'field' },
      h('p', { class: 'label' }, sources.length ? 'Nouvelles étapes' : 'Étapes'),
      h('p', { class: 'hint' }, 'Tu peux aussi les ajouter plus tard.'), draft.steps.el),
    has('collectibles') && !draft.copy && counterEditor(),
    has('checklist') && h('div', { id: 'lien-steam' }, steamLink()),
    toggle('Passer ce run en direct tout de suite', draft.live, v => { draft.live = v; }),
    h('div', { class: 'row' }, h('button', { class: 'btn primary big', type: 'submit' }, 'Créer le run')));
}

// Une ligne vide attend toujours en bas : elle est ignorée à la création.
function counterEditor() {
  const list = h('div', { class: 'counter-rows' });
  const text = (c, key, label, extra) => h('input', {
    value: c[key], placeholder: extra.placeholder, 'aria-label': label, autocomplete: 'off', ...extra,
    oninput: e => { c[key] = e.target.value; if (c === draft.counters.at(-1)) add(); },
  });
  function row(c) {
    const el = h('div', { class: 'row' },
      text(c, 'label', 'Nom du compteur', { type: 'text', maxLength: 40, placeholder: 'Boss' }),
      text(c, 'total', 'Total à atteindre', { type: 'number', min: 1, max: 9999, placeholder: '22', class: 'total' }),
      h('button', { class: 'btn cross', type: 'button', title: 'Enlever ce compteur', 'aria-label': 'Enlever ce compteur', onclick: () => {
        draft.counters.splice(draft.counters.indexOf(c), 1);
        el.remove();
        if (!draft.counters.length) add();
        list.lastElementChild.querySelector('input').focus();
      } }, '×'));
    return el;
  }
  function add() { const c = { label: '', total: '' }; draft.counters.push(c); list.append(row(c)); }
  list.append(...draft.counters.map(row));
  if (!draft.counters.length) add();
  return h('div', { class: 'field' }, h('p', { class: 'label' }, 'Compteurs'),
    h('p', { class: 'hint' }, 'Ce que tu veux compter, et combien il y en a dans le jeu.'), list);
}

function filledCounters() {
  return draft.counters.map(c => ({ label: c.label.trim(), total: Number(c.total) })).filter(c => c.label || c.total).map(c => {
    if (!c.label) throw new Error('Donne un nom à chaque compteur.');
    if (!Number.isInteger(c.total) || c.total < 1) throw new Error(`Combien de « ${c.label} » y a-t-il ? Écris le total à côté.`);
    return c;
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
    steps: draft.modules.has('steps') ? draft.steps.value() : [],
    collectibles: draft.modules.has('collectibles') ? filledCounters() : [],
    live: draft.live,
  }));
  button.disabled = false;
  if (!result) return;
  toast('Run créé');
  if (result.warning) toast(result.warning);
  location.hash = draft.live ? '#direct' : '#jeux';
}
