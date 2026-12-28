import { h, region } from './dom.js';
import { call, attempt } from './api.js';
import { showTheme } from './decor.js';
import { checkVersion, notify, onChange, refresh, store } from './store.js';
import * as live from './views/live.js';
import * as games from './views/games.js';
import * as add from './views/add.js';
import * as channel from './views/channel.js';
import * as commands from './views/commands.js';
import * as overlay from './views/overlay.js';
import * as settings from './views/settings.js';
import { updateButton } from './views/software.js';
import * as welcome from './views/welcome.js';

const PAGES = {
  direct: { label: 'En direct', view: live },
  jeux: { label: 'Jeux', view: games },
  chaine: { label: 'Ma chaîne', view: channel },
  commandes: { label: 'Commandes', view: commands },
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
  // Au-dessus de chaque page : une demande du chat ne doit pas se rater parce
  // qu'on était dans les réglages.
  const bot = state?.live.bot;
  const update = !store.updateLater && store.update?.available;
  region(document.getElementById('demande'), [state?.live.nightmare, bot?.error && [bot.state, bot.error], update], () => [
    bot?.error && botTrouble(bot),
    state?.live.nightmare && nightmareRequest(state.live),
    update && updateNotice(store.update),
  ]);
  region(document.getElementById('status'), [online, bot], () => {
    if (!online) return h('span', { class: 'bot off' }, 'Dashboard injoignable');
    if (!bot) return null;
    const labels = { connected: 'Bot connecté', starting: 'Bot en cours de connexion', retrying: 'Bot déconnecté', running: 'Bot lancé', stopped: 'Bot arrêté' };
    return [
      h('span', { class: `bot ${bot.state}`, title: bot.login ? `Compte : ${bot.login}` : '' }, labels[bot.state]),
      bot.state === 'stopped' && (bot.configured
        ? h('button', { class: 'btn small', type: 'button', onclick: () => botAction('start') }, 'Lancer')
        : h('a', { class: 'btn small', href: '#parametres/comptes' }, 'Relier Twitch')),
      bot.can_stop && h('button', { class: 'btn small quiet', type: 'button', onclick: () => botAction('stop') }, 'Arrêter'),
    ];
  });
}

function botTrouble(bot) {
  const title = bot.state === 'connected' ? 'Le bot répond encore, mais s’arrêtera à la prochaine coupure. ' : 'Le bot n’est pas dans le chat. ';
  return h('div', { class: 'notice' },
    h('p', {}, h('strong', {}, title), bot.error, bot.state === 'retrying' && ' RoadMaper réessaie tout seul.'),
    bot.fix
      ? h('a', { class: 'btn primary', href: '#parametres/comptes' }, bot.fix === 'chaine' ? 'Corriger la chaîne' : 'Reconnecter mon compte')
      : h('button', { class: 'btn', type: 'button', onclick: () => botAction('start') }, 'Réessayer maintenant'));
}

function updateNotice({ available, url, installable }) {
  return h('div', { class: 'notice calm' },
    h('p', {}, h('strong', {}, `RoadMaper ${available} est sorti. `), installable ? 'Tes fiches et tes réglages restent.' : 'Télécharge-le, ferme RoadMaper, puis lance l’installation : tes fiches et tes réglages restent.'),
    h('div', { class: 'row' },
      updateButton(url, installable),
      h('button', { class: 'btn', type: 'button', onclick: () => { store.updateLater = true; notify(); } }, 'Plus tard')));
}

function nightmareRequest({ nightmare, current }) {
  const mode = `Mode ${store.settings.chat.nightmare.label}`;
  const answer = (value, done) => async () => {
    await attempt(() => call(`/api/game/${current}/update`, 'POST', { field: 'nightmare', value }), done);
    refresh();
  };
  return h('div', { class: 'notice' },
    h('p', {}, h('strong', {}, `${mode} demandé par ${nightmare}. `), 'Passe le jeu dans la difficulté la plus dure, puis confirme.'),
    h('div', { class: 'row' },
      h('button', { class: 'btn danger', type: 'button', onclick: answer(true, `${mode} activé`) }, "C'est fait"),
      h('button', { class: 'btn', type: 'button', onclick: answer(false, 'Demande ignorée') }, 'Ignorer')));
}

async function botAction(action) {
  await attempt(() => call('/api/bot', 'POST', { action }));
  refresh();
}

onChange(() => {
  document.title = `${store.settings.channel_name} | RoadMaper`;
  drawChrome();
  PAGES[page].view.draw?.();
});

showTheme(store.settings.theme);
window.addEventListener('hashchange', navigate);
navigate();
if (store.desktop) {
  checkVersion();
  setInterval(checkVersion, 6 * 3600 * 1000);
}

// Suit ce qui se passe dans le chat. En pause quand l'onglet est caché, avec
// une mise à jour immédiate au retour.
setInterval(() => { if (!document.hidden) refresh(); }, 2500);
document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
