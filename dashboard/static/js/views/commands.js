import { confirmDialog, field, h, openDialog, region } from '../dom.js';
import { catalog, saveSettings, store } from '../store.js';

const TAGS = { '{pseudo}': 'Pseudo du viewer', '{jeu}': 'Jeu en cours', '{morts}': 'Nombre de morts' };
let mine = null;

export function enter(main) {
  mine = h('section', {});
  const rest = h('section', {});
  main.append(h('div', { class: 'page-head' }, h('h1', {}, 'Commandes du chat')), h('div', { class: 'narrow settings-body' }, mine, rest));
  drawMine();
  drawBuiltIn(rest);
}

export function leave() { mine = null; }

const words = names => names.map(name => `!${name}`).join(' ');
const parse = text => text.split(/[\s,;]+/).filter(Boolean);
const cross = (label, onclick, data) => h('button', { class: 'btn cross', type: 'button', title: 'Supprimer', 'aria-label': `Supprimer ${label}`, data, onclick }, '×');

// ── Commandes créées par le streamer ────────────────────────────────────────

async function saveMine(list, success) {
  const saved = await saveSettings({ chat: { custom: list } }, success);
  if (mine) drawMine();
  return saved;
}

function drawMine() {
  const list = store.settings.chat.custom;
  const replace = (i, patch) => list.map((c, j) => (j === i ? { ...c, ...patch } : c));
  region(mine, null, () => [
    h('h2', {}, 'Tes commandes'),
    list.length
      ? h('ul', { class: 'custom' }, list.map((c, i) => h('li', {},
        h('input', { type: 'checkbox', checked: c.enabled, 'aria-label': `Activer ${words(c.names)}`, onchange: e => saveMine(replace(i, { enabled: e.target.checked })) }),
        h('div', {}, h('strong', {}, words(c.names)), h('span', { class: 'reply' }, c.reply),
          h('small', {}, c.mod ? 'Toi et tes modérateurs' : `Tout le monde, ${c.cooldown ? `${c.cooldown} s entre deux réponses` : 'sans délai'}`)),
        h('button', { class: 'btn small', type: 'button', 'aria-label': `Modifier ${words(c.names)}`, onclick: () => edit(c, next => saveMine(replace(i, next), 'Commande modifiée')) }, 'Modifier'),
        cross(words(c.names), () => confirmDialog(`Supprimer ${words(c.names)} ?`, 'Le bot n’y répondra plus.', 'Supprimer', () => saveMine(list.filter((_, j) => j !== i), 'Commande supprimée'))))))
      : h('p', { class: 'hint' }, 'Le bot peut répondre un texte de ton choix. Par exemple, !discord donne le lien de ton serveur.'),
    h('button', { class: 'btn primary', type: 'button', onclick: () => edit(null, next => saveMine([...list, next], 'Commande créée')) }, 'Nouvelle commande'),
  ], true);
}

function edit(command, save) {
  const c = command || { names: [], reply: '', mod: false, cooldown: 10, enabled: true };
  const name = h('input', { type: 'text', required: true, maxLength: 140, spellcheck: false, autocomplete: 'off', value: words(c.names), placeholder: '!discord' });
  const reply = h('textarea', { rows: 3, required: true, maxLength: 400, value: c.reply, placeholder: 'Rejoins-nous sur https://discord.gg/…' });
  const who = h('select', {}, h('option', { value: '', selected: !c.mod }, 'Tout le monde'), h('option', { value: 'mod', selected: c.mod }, 'Toi et tes modérateurs'));
  const cooldown = h('input', { type: 'number', min: 0, max: 3600, value: c.cooldown });
  const insert = tag => { reply.setRangeText(tag, reply.selectionStart, reply.selectionEnd, 'end'); reply.focus(); };
  openDialog(command ? 'Modifier la commande' : 'Nouvelle commande', close => h('form', {
    onsubmit: async e => {
      e.preventDefault();
      const next = { ...c, names: parse(name.value), reply: reply.value, mod: who.value === 'mod', cooldown: Math.floor(Number(cooldown.value) || 0) };
      if (await save(next)) close(); // refusée : la fenêtre reste ouverte, rien n'est perdu
    },
  },
  field('Mot à taper', name, 'Plusieurs mots séparés par un espace lancent la même commande.'),
  field('Réponse du bot', reply),
  h('div', { class: 'row tags' }, h('span', { class: 'hint' }, 'Ajouter :'), Object.entries(TAGS).map(([tag, label]) => h('button', { class: 'btn small', type: 'button', onclick: () => insert(tag) }, label))),
  h('div', { class: 'grid2' }, field('Qui peut l’utiliser', who), field('Délai en secondes', cooldown, 'Ne concerne pas les modérateurs.')),
  h('div', { class: 'row end' }, h('button', { class: 'btn', type: 'button', onclick: close }, 'Annuler'),
    h('button', { class: 'btn primary', type: 'submit' }, command ? 'Enregistrer' : 'Créer'))));
  name.focus();
}

// ── Commandes de RoadMaper ──────────────────────────────────────────────────

function drawBuiltIn(zone) {
  const { commands, norage } = store.settings.chat;
  const all = Object.entries(catalog.commands).filter(([key]) => !commands[key].removed);
  const removed = Object.entries(catalog.commands).filter(([key]) => commands[key].removed);
  // Supprimer garde le mot et le délai : on peut toujours revenir en arrière.
  const remove = async key => {
    if (await saveSettings({ chat: { commands: { [key]: { removed: true } } } }, 'Commande supprimée, à remettre en bas de la page si besoin')) drawBuiltIn(zone);
  };
  const restore = async key => {
    if (await saveSettings({ chat: { commands: { [key]: { removed: false, enabled: true } } } }, 'Commande remise')) drawBuiltIn(zone);
  };
  const number = (key, min) => h('input', { type: 'number', min, max: 1440, value: norage[key], onchange: e => saveSettings({ chat: { norage: { [key]: Math.floor(Number(e.target.value) || min) } } }) });
  const label = key => h('input', {
    type: 'text', maxLength: 30, value: store.settings.chat[key].label, onchange: async e => {
      await saveSettings({ chat: { [key]: { label: e.target.value } } });
      e.target.value = store.settings.chat[key].label;
    },
  });
  region(zone, null, () => [
    h('h2', {}, 'Commandes de RoadMaper, pour tous les viewers'),
    h('p', { class: 'hint' }, 'Change le mot à taper en cliquant dessus. Plusieurs mots séparés par un espace lancent la même commande.'),
    h('p', { class: 'hint' }, 'Le délai évite que le bot se répète. Il ne concerne pas les modérateurs.'),
    commandTable(all.filter(([, i]) => !i.mod), commands, 'Ce qu’elle fait', remove),
    h('h2', {}, 'Commandes de RoadMaper, pour toi et tes modérateurs'),
    commandTable(all.filter(([, i]) => i.mod), commands, 'Effet', remove),
    removed.length > 0 && [
      h('h2', {}, 'Commandes supprimées'),
      h('ul', { class: 'custom' }, removed.map(([key, info]) => h('li', {},
        h('div', {}, h('strong', {}, words(commands[key].names)), h('span', { class: 'reply' }, info.label)),
        h('button', { class: 'btn small', type: 'button', 'aria-label': `Remettre ${words(commands[key].names)}`, data: { focus: `commande-${key}` }, onclick: () => restore(key) }, 'Remettre')))),
    ],
    h('h2', {}, 'Avec un autre bot, comme WizeBot'),
    h('p', { class: 'hint' }, 'Les deux bots peuvent réagir au même mot : RoadMaper fait l’action, l’autre joue un son ou envoie un message. Donne-leur le même mot et le même délai, sinon l’un réagit sans l’autre.'),
    h('h2', {}, 'Timer prolongé par le chat'),
    h('div', { class: 'grid2' },
      field('Minutes ajoutées à chaque fois', number('minutes', 1)),
      field('Durée maximale, en minutes', number('max_minutes', 0), '0 pour ne pas limiter. Au-delà, le chat n’ajoute plus rien.'),
      field('Texte affiché dans l’overlay', label('norage'))),
    h('h2', {}, 'Difficulté demandée par le chat'),
    h('div', { class: 'grid2' }, field('Nom du mode', label('nightmare'), 'Affiché dans le chat, le dashboard et l’overlay.')),
  ], true);
}

function commandTable(list, commands, effect, remove) {
  if (!list.length) return h('p', { class: 'hint' }, 'Tu les as toutes supprimées.');
  const save = (key, patch) => saveSettings({ chat: { commands: { [key]: patch } } });
  const withDelay = list.some(([, info]) => !info.mod);
  const current = key => words(store.settings.chat.commands[key].names);
  return h('div', { class: 'table-wrap' }, h('table', { class: 'commands' },
    h('thead', {}, h('tr', {}, ['Commande', effect, withDelay && 'Délai'].filter(Boolean).map(t => h('th', { scope: 'col' }, t)), h('td', {}))),
    h('tbody', {}, list.map(([key, info]) => h('tr', {},
      h('td', {}, h('div', { class: 'command' },
        h('input', { type: 'checkbox', checked: commands[key].enabled, 'aria-label': `Activer : ${info.label}`, onchange: e => save(key, { enabled: e.target.checked }) }),
        h('input', {
          type: 'text', value: current(key), maxLength: 140, spellcheck: false, autocomplete: 'off', 'aria-label': `Mot à taper : ${info.label}`,
          onchange: async e => {
            await save(key, { names: parse(e.target.value) });
            e.target.value = current(key); // mis en forme, ou l'ancien s'il est refusé
          },
        }))),
      h('td', {}, info.label),
      withDelay && h('td', {}, h('input', {
        type: 'number', min: 0, max: 3600, value: commands[key].cooldown, 'aria-label': `Délai en secondes : ${info.label}`,
        onchange: e => save(key, { cooldown: Math.floor(Number(e.target.value) || 0) }),
      }), ' s'),
      h('td', {}, cross(`${current(key)} : ${info.label}`, () => remove(key), { focus: `commande-${key}` })))))));
}
