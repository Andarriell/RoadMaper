import { field, h, region, toggle } from '../dom.js';
import { attempt, call } from '../api.js';
import { catalog, saveSettings, store } from '../store.js';
import { loadAccounts, steamPanel, stopPolling, twitchPanel } from './accounts.js';
import { hotkeys, leaveHotkeys } from './hotkeys.js';
import { software } from './software.js';
import { dropDraft, themeEditor } from './theme_editor.js';

const TABS = {
  apparence: ['Apparence', themeEditor],
  affichage: ['Affichage', sections],
  comptes: ['Comptes', accounts],
  ...(store.desktop ? { raccourcis: ['Raccourcis', hotkeys], logiciel: ['Logiciel', software] } : { securite: ['Mot de passe', password] }),
};

let tab = null;

export function enter(main, wanted) {
  tab = TABS[wanted] ? wanted : 'apparence';
  const zone = h('div', { class: 'settings-body' });
  main.append(h('div', { class: 'page-head' }, h('h1', {}, 'Paramètres')),
    h('div', { class: 'settings' },
      h('nav', { class: 'side-tabs', 'aria-label': 'Paramètres' }, Object.entries(TABS).map(([key, [label]]) =>
        h('a', { href: `#parametres/${key}`, 'aria-current': key === tab ? 'page' : null }, label))), zone));
  TABS[tab][1](zone);
}

export function leave() { dropDraft(); stopPolling(); leaveHotkeys(); }

function sections(zone) {
  region(zone, null, () => [
    h('h2', {}, 'Sections du dashboard'),
    h('p', { class: 'hint' }, 'Une section masquée garde ses données : tu peux la réafficher quand tu veux.'),
    Object.entries(catalog.sections).map(([key, label]) => toggle(label, store.settings.sections[key], v => saveSettings({ sections: { [key]: v } }))),
  ], true);
}

async function accounts(zone) {
  const twitch = h('div', {}), steam = h('div', {});
  zone.append(h('h2', {}, 'Twitch'), twitch, h('h2', {}, 'Steam'), steam);
  await loadAccounts();
  twitchPanel(twitch);
  steamPanel(steam);
}

function password(zone) {
  const current = h('input', { type: 'password', required: true, autocomplete: 'current-password' });
  const next = h('input', { type: 'password', required: true, minLength: 8, autocomplete: 'new-password' });
  region(zone, null, () => [
    h('h2', {}, 'Changer le mot de passe'),
    h('form', {
      onsubmit: async e => {
        e.preventDefault();
        if (await attempt(() => call('/api/password', 'POST', { current: current.value, password: next.value }), 'Mot de passe changé')) e.target.reset();
      },
    }, field('Mot de passe actuel', current), field('Nouveau mot de passe', next, '8 caractères minimum. Les autres navigateurs connectés devront se reconnecter.'),
    h('button', { class: 'btn primary', type: 'submit' }, 'Changer le mot de passe')),
    h('h2', {}, 'Se déconnecter'),
    h('button', { class: 'btn', type: 'button', onclick: async () => { if (await attempt(() => call('/deconnexion', 'POST', {}))) location.href = '/connexion'; } }, 'Se déconnecter de ce navigateur'),
  ], true);
}
