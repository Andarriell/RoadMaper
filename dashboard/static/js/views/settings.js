import { field, h, region, toggle } from '../dom.js';
import { attempt, call } from '../api.js';
import { catalog, saveSettings, store } from '../store.js';
import { loadAccounts, steamPanel, stopPolling, twitchPanel } from './accounts.js';
import { software } from './software.js';
import { dropDraft, themeEditor } from './theme_editor.js';

const TABS = {
  apparence: ['Apparence', themeEditor],
  affichage: ['Affichage', sections],
  chat: ['Commandes du chat', chat],
  comptes: ['Comptes', accounts],
  ...(store.desktop ? { logiciel: ['Logiciel', software] } : { securite: ['Mot de passe', password] }),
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

export function leave() { dropDraft(); stopPolling(); }

function sections(zone) {
  region(zone, null, () => [
    h('h2', {}, 'Sections du dashboard'),
    h('p', { class: 'hint' }, 'Une section masquée garde ses données : tu peux la réafficher quand tu veux.'),
    Object.entries(catalog.sections).map(([key, label]) => toggle(label, store.settings.sections[key], v => saveSettings({ sections: { [key]: v } }))),
  ], true);
}

function chat(zone) {
  const { commands, norage } = store.settings.chat;
  const row = ([name, info]) => h('tr', {},
    h('td', {}, toggle(`!${name}`, commands[name].enabled, v => saveSettings({ chat: { commands: { [name]: { enabled: v } } } }))),
    h('td', {}, info.label),
    !info.mod && h('td', {}, h('input', {
      type: 'number', min: 0, max: 3600, value: commands[name].cooldown, 'aria-label': `Délai de !${name} en secondes`,
      onchange: e => saveSettings({ chat: { commands: { [name]: { cooldown: Math.floor(Number(e.target.value) || 0) } } } }),
    }), ' s'));
  const number = (key, min) => h('input', { type: 'number', min, max: 1440, value: norage[key], onchange: e => saveSettings({ chat: { norage: { [key]: Math.floor(Number(e.target.value) || min) } } }) });
  const all = Object.entries(catalog.commands);
  region(zone, null, () => [
    h('h2', {}, 'Pour tous les viewers'),
    h('p', { class: 'hint' }, 'Le délai évite que le bot se répète. Il ne concerne pas les modérateurs. Si un autre bot, comme WizeBot, réagit à la même commande, mets le même délai des deux côtés : sinon l’un réagit sans l’autre.'),
    h('div', { class: 'table-wrap' }, h('table', {}, h('thead', {}, h('tr', {}, ['Commande', 'Ce qu’elle répond', 'Délai'].map(t => h('th', { scope: 'col' }, t)))), h('tbody', {}, all.filter(([, i]) => !i.mod).map(row)))),
    h('h2', {}, 'Timer no rage'),
    h('div', { class: 'grid2' }, field('Minutes ajoutées par !norage', number('minutes', 1)), field('Durée maximale du timer, en minutes', number('max_minutes', 0), '0 pour ne pas limiter. Au-delà, !norage n’ajoute plus rien.')),
    h('h2', {}, 'Réservées à toi et tes modérateurs'),
    h('div', { class: 'table-wrap' }, h('table', {}, h('thead', {}, h('tr', {}, ['Commande', 'Effet'].map(t => h('th', { scope: 'col' }, t)))), h('tbody', {}, all.filter(([, i]) => i.mod).map(row)))),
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
