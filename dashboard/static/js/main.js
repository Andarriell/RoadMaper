import { h, region } from './dom.js';
import { call, attempt } from './api.js';
import { applyTheme } from './theme.js';
import { onChange, refresh, store } from './store.js';
import * as live from './views/live.js';
import * as games from './views/games.js';
import * as add from './views/add.js';
import * as channel from './views/channel.js';
import * as overlay from './views/overlay.js';
import * as settings from './views/settings.js';
import * as welcome from './views/welcome.js';

const PAGES = {
  direct: { label: 'En direct', view: live },
  jeux: { label: 'Jeux', view: games },
  chaine: { label: 'Ma chaîne', view: channel },
  overlay: { label: 'Overlay OBS', view: overlay },
  parametres: { label: 'Paramètres', view: settings },
  ajouter: { view: add, parent: 'jeux' },
  bienvenue: { view: welcome },
};

const main = document.getElementById('contenu');
let page = null;

function navigate() {
  const [name, ...rest] = decodeURIComponent(location.hash.slice(1)).split('/');
  const next = PAGES[name] ? name : 'direct';
  const arg = rest.join('/');
  // « En direct » suit le run en cours ; « direct/fichier » ouvre un autre run.
  store.viewed = next === 'direct' && arg ? arg : null;
  if (page) PAGES[page].view.leave?.();
  page = next;
  main.className = `page-${page}`;
  main.replaceChildren();
  PAGES[page].view.enter(main, arg);
  drawChrome();
  window.scrollTo(0, 0);
  refresh();
}

function drawChrome() {
  const { settings: s, state, online } = store;
  region(document.getElementById('brand'), [s.channel_name, s.logo], () => [
    s.logo && h('img', { src: `/logo?${s.logo}`, alt: '' }),
    h('span', {}, s.channel_name),
  ]);
  region(document.getElementById('tabs'), page, () => Object.entries(PAGES)
    .filter(([, p]) => p.label)
    .map(([key, p]) => h('a', {
      href: `#${key}`, 'aria-current': (PAGES[page].parent || page) === key ? 'page' : null,
    }, p.label)));
  const bot = state?.live.bot;
  region(document.getElementById('status'), [online, bot], () => {
    if (!online) return h('span', { class: 'bot off' }, 'Dashboard injoignable');
    if (!bot) return null;
    const labels = { connected: 'Bot connecté', starting: 'Bot en cours de connexion', running: 'Bot lancé', stopped: 'Bot arrêté' };
    return [
      h('span', { class: `bot ${bot.state}`, title: bot.error || (bot.login && `Compte : ${bot.login}`) || '' }, labels[bot.state]),
      bot.state === 'stopped' && h('button', { class: 'btn small', type: 'button', onclick: () => botAction('start') }, 'Lancer'),
      bot.can_stop && h('button', { class: 'btn small quiet', type: 'button', onclick: () => botAction('stop') }, 'Arrêter'),
    ];
  });
}

async function botAction(action) {
  await attempt(() => call('/api/bot', 'POST', { action }));
  refresh();
}

onChange(() => {
  document.title = `${store.settings.channel_name} | streamdash`;
  drawChrome();
  PAGES[page].view.draw?.();
});

applyTheme(store.settings.theme);
window.addEventListener('hashchange', navigate);
navigate();

// Suit ce qui se passe dans le chat. En pause quand l'onglet est caché, avec
// une mise à jour immédiate au retour.
setInterval(() => { if (!document.hidden) refresh(); }, 2500);
document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
