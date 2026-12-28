import { field, h, region } from '../dom.js';
import { showTheme } from '../decor.js';
import { command, saveSettings, store } from '../store.js';
import { loadAccounts, stopPolling, twitchPanel } from './accounts.js';
import { obsGuide } from './overlay.js';
import { presetPicker } from './theme_editor.js';

const STEPS = ['Twitch', 'Apparence', 'OBS', 'Premier jeu'];
let zone = null;

export function enter(main) {
  zone = h('div', { class: 'narrow welcome' });
  main.append(zone);
  show(0);
}

export function leave() { stopPolling(); zone = null; }

async function show(step) {
  if (!zone) return;
  const body = h('div', { class: 'welcome-body' });
  const next = (label = 'Continuer', kind = 'primary') => h('button', { class: `btn big ${kind}`, type: 'button', onclick: () => show(step + 1) }, label);
  region(zone, null, () => [
    h('ol', { class: 'welcome-steps' }, STEPS.map((label, i) => h('li', { class: i < step ? 'done' : i === step ? 'here' : '', 'aria-current': i === step ? 'step' : null }, h('span', { class: 'mark' }), label))),
    body,
  ], true);

  if (step === 0) {
    const panel = h('div', {}), foot = h('div', { class: 'row' }, next('Plus tard', 'quiet'));
    body.append(h('h1', {}, 'Relie ton compte Twitch'),
      h('p', {}, 'Le bot pourra répondre dans ton chat, et ton dashboard suivra tout seul le jeu affiché sur ta chaîne.'), panel, foot);
    const accounts = await loadAccounts();
    if (accounts?.twitch.connected) foot.replaceChildren(next());
    twitchPanel(panel, login => {
      if (store.settings.channel_name === 'Ma chaîne') saveSettings({ channel_name: login }, '');
      foot.replaceChildren(next());
    });
  } else if (step === 1) {
    const name = h('input', { type: 'text', maxLength: 40, value: store.settings.channel_name });
    const picker = h('div', {});
    const draw = () => region(picker, null, () => presetPicker(store.settings.theme.preset, async theme => {
      showTheme(theme);
      await saveSettings({ theme }, '');
      draw();
    }), true);
    draw();
    body.append(h('h1', {}, 'Choisis ton style'), h('p', {}, 'Couleurs, polices et logo se règlent en détail dans Paramètres.'), picker,
      field('Nom affiché', name),
      h('button', { class: 'btn big primary', type: 'button', onclick: async () => { if (await saveSettings({ channel_name: name.value }, '')) show(2); } }, 'Continuer'));
  } else if (step === 2) {
    body.append(h('h1', {}, 'Montre ton run à l’écran'),
      h('p', {}, 'L’overlay affiche ton parcours et tes morts par-dessus ton jeu, dans OBS. Tu retrouveras ces étapes dans la page Overlay OBS.'),
      obsGuide(), h('div', { class: 'row' }, next(), next('Plus tard', 'quiet')));
  } else {
    body.append(h('h1', {}, 'Tout est prêt'), h('p', {}, 'Il ne manque que le jeu que tu streames en ce moment.'),
      h('div', { class: 'row' }, h('a', { class: 'btn big primary', href: '#ajouter' }, 'Ajouter mon premier jeu'), h('a', { class: 'btn big quiet', href: '#direct' }, 'Aller au dashboard')),
      h('p', { class: 'hint' }, `Dans ton chat, ${command('run')} dira où tu en es. Tu peux renommer les commandes et créer les tiennes dans `,
        h('a', { href: '#commandes' }, 'Commandes'), '.'));
  }
}
