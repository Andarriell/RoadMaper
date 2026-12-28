import { field, h, region, toast, toggle } from '../dom.js';
import { attempt, call } from '../api.js';
import { route } from '../route.js';
import { motionReduced, play, showTheme } from '../decor.js';
import { contrast, loadFont, themeVars } from '../theme.js';
import { catalog, notify, saveSettings, store } from '../store.js';

const COLORS = {
  bg: 'Fond', panel: 'Panneaux', text: 'Texte', accent: 'Couleur principale', danger: 'Boss et morts', success: 'Réussite',
};
const OTHER = 'Autre…';

let draft = null;

const presetTheme = key => { const { label, ...theme } = structuredClone(catalog.presets[key]); return { preset: key, ...theme }; };

export function presetPicker(selected, onPick) {
  return h('div', { class: 'presets', role: 'radiogroup', 'aria-label': 'Thèmes' }, Object.entries(catalog.presets).map(([key, p]) => {
    loadFont(p.font_title);
    return h('button', {
      type: 'button', role: 'radio', 'aria-checked': String(selected === key), class: 'preset', data: { decor: p.decor }, style: themeVars(p),
      onclick: () => onPick(presetTheme(key)),
    }, h('span', { class: 'preset-name' }, p.label), route(['story', 'boss', 'story', 'story', 'ending'], 2, { small: true, label: '' }));
  }));
}

// Quitter la page sans enregistrer rend au dashboard son thème enregistré.
export function dropDraft() {
  if (draft) showTheme(store.settings.theme);
  draft = null;
}

export function themeEditor(zone) {
  draft = draft || structuredClone(store.settings.theme);
  const redraw = () => { showTheme(draft); themeEditor(zone); };
  const custom = patch => { Object.assign(draft, patch, { preset: 'perso' }); showTheme(draft); drawFoot(); };
  const foot = h('div', { class: 'savebar' });
  const warn = h('div', {});

  function drawFoot() {
    const dirty = JSON.stringify(draft) !== JSON.stringify(store.settings.theme);
    region(foot, [dirty, draft], () => dirty && [
      h('p', {}, 'Aperçu en cours, pas encore enregistré.'),
      h('button', { class: 'btn', type: 'button', onclick: () => { draft = structuredClone(store.settings.theme); redraw(); } }, 'Annuler'),
      h('button', { class: 'btn primary', type: 'button', onclick: async () => { if (await saveSettings({ theme: draft }, 'Thème enregistré')) { draft = structuredClone(store.settings.theme); redraw(); } } }, 'Enregistrer le thème'),
    ], true);
    const c = draft.colors;
    const weak = [['text', 'bg', 'Le texte se lit mal sur le fond'], ['text', 'panel', 'Le texte se lit mal sur les panneaux'], ['accent', 'bg', 'La couleur principale ressort mal sur le fond']]
      .filter(([a, b], i) => contrast(c[a], c[b]) < (i < 2 ? 4.5 : 2.5));
    region(warn, weak, () => weak.length > 0 && h('p', { class: 'warn' }, `${weak.map(w => w[2]).join('. ')}. Éclaircis l'une ou assombris l'autre.`), true);
  }

  region(zone, null, () => [
    h('h2', {}, 'Thème'),
    presetPicker(draft.preset, theme => { draft = theme; redraw(); }),
    h('h2', {}, 'Couleurs'),
    h('div', { class: 'swatches' }, Object.entries(COLORS).map(([key, label]) => swatch(label, draft.colors[key], value => custom({ colors: { ...draft.colors, [key]: value } })))),
    warn,
    h('h2', {}, 'Polices et formes'),
    h('div', { class: 'grid2' },
      fontField('Titres et chiffres', 'title', draft.font_title, font_title => custom({ font_title })),
      fontField('Texte', 'body', draft.font_body, font_body => custom({ font_body }))),
    h('div', { class: 'segments', role: 'group', 'aria-label': 'Forme des angles' }, Object.entries(catalog.shapes).map(([key, label]) => h('button', {
      type: 'button', 'aria-pressed': String(draft.shape === key), onclick: () => { Object.assign(draft, { shape: key, preset: 'perso' }); redraw(); },
    }, label))),
    h('h2', {}, 'Décor'),
    field('Derrière le dashboard', h('select', { class: 'short', onchange: e => custom({ decor: e.target.value }) },
      Object.entries(catalog.decors).map(([key, label]) => h('option', { value: key, selected: draft.decor === key }, label))),
    "L'overlay OBS en reprend l'ambiance, sans l'animation."),
    toggle('Animer le décor', store.settings.animations, async animations => { await saveSettings({ animations }, ''); play(); },
      motionReduced() ? 'Windows demande de réduire les animations : le décor reste fixe.' : 'Décoche si ton PC a du mal à suivre pendant un jeu.'),
    h('h2', {}, 'Chaîne'),
    identity(zone),
    h('h2', {}, 'Partager un thème'),
    h('p', { class: 'hint' }, 'Le fichier ne contient que les couleurs, les polices, les angles et le décor.'),
    h('div', { class: 'row' },
      h('button', { class: 'btn', type: 'button', onclick: exportTheme }, 'Exporter mon thème'),
      h('label', { class: 'btn' }, 'Importer un thème', h('input', { type: 'file', accept: '.json', class: 'visually-hidden', onchange: e => importTheme(e.target.files[0], redraw) }))),
    foot,
  ], true);
  drawFoot();
}

function swatch(label, value, onInput) {
  const text = h('input', {
    type: 'text', value, maxLength: 7, spellcheck: false, 'aria-label': `${label}, code couleur`,
    onchange: e => { const v = e.target.value.trim().toLowerCase(); if (/^#[0-9a-f]{6}$/.test(v)) { picker.value = v; onInput(v); } else e.target.value = picker.value; },
  });
  const picker = h('input', { type: 'color', value, 'aria-label': label, oninput: e => { text.value = e.target.value; onInput(e.target.value); } });
  return h('div', { class: 'swatch' }, picker, h('div', {}, h('span', {}, label), text));
}

function fontField(label, kind, value, onPick) {
  const known = catalog.fonts[kind];
  const listed = known.includes(value);
  const other = h('input', {
    type: 'text', value: listed ? '' : value, maxLength: 40, hidden: listed, placeholder: 'Nom exact de la police', 'aria-label': `${label}, autre police`,
    onchange: e => { if (e.target.value.trim()) onPick(e.target.value.trim()); },
  });
  const select = h('select', { onchange: e => { other.hidden = e.target.value !== OTHER; if (e.target.value === OTHER) other.focus(); else onPick(e.target.value); } },
    known.map(f => h('option', { value: f, selected: f === value }, f)), h('option', { value: OTHER, selected: !listed }, OTHER));
  const wrap = field(label, select, 'Avec « Autre… », écris le nom d’une police de Google Fonts ou installée sur ton PC.');
  select.after(other);
  return wrap;
}

function identity(zone) {
  const s = store.settings;
  const name = h('input', { type: 'text', value: s.channel_name, maxLength: 40, required: true });
  const upload = async file => {
    if (!file) return;
    const form = new FormData();
    form.append('logo', file);
    const result = await attempt(() => call('/api/settings/logo', 'POST', form), 'Logo enregistré');
    if (result) { s.logo = `${result.logo}?${Date.now()}`; notify(); themeEditor(zone); }
  };
  const nameField = field('Nom affiché', name, 'En haut du dashboard et dans les réponses du bot.');
  const line = h('div', { class: 'row' });
  name.replaceWith(line);
  line.append(name, h('button', { class: 'btn', type: 'submit' }, 'Enregistrer'));
  return h('div', { class: 'grid2' },
    h('form', { onsubmit: e => { e.preventDefault(); saveSettings({ channel_name: name.value }, 'Nom enregistré'); } },
      nameField),
    h('div', { class: 'field' }, h('span', { class: 'label' }, 'Logo'), h('div', { class: 'row' },
      s.logo && h('img', { class: 'logo-preview', src: `/logo?${s.logo}`, alt: 'Logo actuel' }),
      h('label', { class: 'btn' }, s.logo ? 'Changer' : 'Choisir une image', h('input', { type: 'file', class: 'visually-hidden', accept: 'image/png,image/jpeg,image/gif,image/webp', onchange: e => upload(e.target.files[0]) })),
      s.logo && h('button', { class: 'btn quiet', type: 'button', onclick: async () => { if (await attempt(() => call('/api/settings/logo', 'DELETE'), 'Logo retiré')) { s.logo = null; notify(); themeEditor(zone); } } }, 'Retirer')),
    h('p', { class: 'hint' }, 'PNG, JPG, GIF ou WebP, 2 Mo maximum.')));
}

function exportTheme() {
  const { preset, ...theme } = draft;
  const url = URL.createObjectURL(new Blob([JSON.stringify({ roadmaper_theme: theme }, null, 2)], { type: 'application/json' }));
  h('a', { href: url, download: 'theme-roadmaper.json' }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function importTheme(file, redraw) {
  try {
    if (!file || file.size > 10000) throw new Error();
    const theme = JSON.parse(await file.text()).roadmaper_theme;
    const colors = Object.fromEntries(Object.keys(COLORS).map(k => [k, theme.colors[k].toLowerCase()]));
    const font = /^[A-Za-z0-9][A-Za-z0-9 -]{0,39}$/;
    if (!Object.values(colors).every(c => /^#[0-9a-f]{6}$/.test(c)) || !font.test(theme.font_title) || !font.test(theme.font_body) || !catalog.shapes[theme.shape]) throw new Error();
    // Un thème exporté avant les décors, ou d'une version plus récente, reste utilisable.
    const decor = Object.hasOwn(catalog.decors, theme.decor) ? theme.decor : 'aucun';
    draft = { preset: 'perso', colors, font_title: theme.font_title, font_body: theme.font_body, shape: theme.shape, decor };
    redraw();
    toast('Thème importé, enregistre-le pour le garder.');
  } catch {
    toast("Ce fichier n'est pas un thème RoadMaper.", 'error');
  }
}
