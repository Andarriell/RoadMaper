// Raccourcis qui marchent depuis le jeu. Logiciel seulement.
import { h, region, toast } from '../dom.js';
import { attempt, call } from '../api.js';
import { catalog, saveSettings, store } from '../store.js';

const MODIFIERS = [16, 17, 18, 91, 92];
let choosing = null, refused = [], draw = () => {};

// Libère les touches le temps d'en choisir une, puis les remet.
const listen = async capture => {
  const result = await attempt(() => call('/api/desktop/hotkeys', 'POST', { capture }));
  refused = result?.refused || [];
};

export function hotkeys(zone) {
  draw = () => region(zone, null, () => [
    h('h2', {}, 'Raccourcis depuis le jeu'),
    h('p', {}, 'Ces touches marchent même quand le jeu est en plein écran, tant que RoadMaper est ouvert.'),
    h('p', { class: 'hint' }, 'Choisis des touches que ton jeu n’utilise pas : il ne les recevra plus. Pour le pavé numérique, laisse Verr. num. allumé.'),
    Object.entries(catalog.hotkeys.actions).map(([key, label]) => row(key, label)),
  ], true);
  draw();
  listen(false).then(draw);
}

export function leaveHotkeys() { stop(); draw = () => {}; }

function row(key, label) {
  const shortcut = store.settings.hotkeys[key];
  return h('div', { class: 'hotkey' },
    h('span', { id: `touche-${key}` }, label),
    h('div', { class: 'row' },
      h('button', {
        class: `btn${choosing === key ? ' primary' : ''}`, type: 'button', data: { focus: key }, 'aria-describedby': `touche-${key}`,
        onclick: () => (choosing === key ? cancel() : choose(key)),
      }, choosing === key ? 'Appuie sur une touche…' : shortcut || 'Choisir une touche'),
      shortcut && choosing !== key && h('button', {
        class: 'btn cross', type: 'button', title: 'Enlever ce raccourci', 'aria-label': `Enlever le raccourci « ${label} »`, onclick: () => save(key, ''),
      }, '×')),
    refused.includes(key) && h('p', { class: 'warn' }, `${shortcut} est déjà pris par un autre programme : choisis une autre touche.`));
}

async function choose(key) {
  document.removeEventListener('keydown', pressed, true);  // on passait d'une ligne à l'autre
  choosing = key;
  draw();
  await listen(true);
  if (choosing === key) document.addEventListener('keydown', pressed, true);
}

function stop() {
  document.removeEventListener('keydown', pressed, true);
  if (choosing) call('/api/desktop/hotkeys', 'POST', { capture: false }).catch(() => {});
  choosing = null;
}

function cancel() { stop(); draw(); }

function pressed(e) {
  e.preventDefault();
  e.stopPropagation();
  if (e.repeat || MODIFIERS.includes(e.keyCode)) return;
  if (e.key === 'Escape') { cancel(); return; }
  const name = catalog.hotkeys.keys[e.keyCode];
  if (!name || e.altKey || e.metaKey) {
    toast('Cette touche ne peut pas servir : prends F1 à F11, le pavé numérique, ou Ctrl+Maj et une lettre.', 'error');
    return;
  }
  save(choosing, `${e.ctrlKey ? 'Ctrl+' : ''}${e.shiftKey ? 'Maj+' : ''}${name}`);
}

async function save(key, shortcut) {
  document.removeEventListener('keydown', pressed, true);
  choosing = null;
  await saveSettings({ hotkeys: { [key]: shortcut } }, shortcut ? `Raccourci : ${shortcut}` : 'Raccourci enlevé');
  await listen(false);
  draw();
  document.querySelector(`[data-focus="${key}"]`)?.focus();
}
