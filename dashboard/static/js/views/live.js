import { confirmDialog, field, h, openDialog, region, toast, toggle } from '../dom.js';
import { attempt, call } from '../api.js';
import { route } from '../route.js';
import { pickSteamGame } from '../steam_search.js';
import { kinds, stepEditor } from '../step_editor.js';
import { catalog, command, refresh, runAction, store, update } from '../store.js';
import { chronoElapsed, drawTime, formatDelta, formatMs, formatTimer } from '../time.js';

let zones = null;
let frame = 0;
let filter = 'tout';
let sheets = [];
let byKeyboard = false;
const revealed = new Set();
const pictures = new Map();

export function enter(main) {
  zones = Object.fromEntries(['picker', 'notice', 'hero', 'left', 'right'].map(k => [k, h('div', { class: `zone-${k}` })]));
  main.append(zones.picker, zones.notice, zones.hero, h('div', { class: 'below' }, zones.left, zones.right));
  // Après un clic à la souris, le bouton rend le focus : sinon Espace le
  // déclencherait de nouveau (« Annuler la dernière »…) au lieu de valider l'étape.
  // Au clavier, detail vaut 0 et le focus reste en place. Un champ de texte, lui, le
  // garde toujours : sinon taper « Manoir » compterait une mort (raccourci M).
  zones.hero.addEventListener('click', e => { if (e.detail > 0 && document.activeElement?.matches('button, a')) document.activeElement.blur(); });
  goKind = 'story';
  goText = '';
  document.addEventListener('keydown', shortcuts);
  tick();
  draw();
  loadSheets();
}

async function loadSheets() {
  sheets = await call('/api/games').catch(() => sheets);
  draw();
  // Changer de fiche reconstruit la page : au clavier, on rend le focus à la
  // liste pour pouvoir continuer à la parcourir.
  if (byKeyboard) zones?.picker.querySelector('select')?.focus();
  byKeyboard = false;
}

export function leave() {
  cancelAnimationFrame(frame);
  document.removeEventListener('keydown', shortcuts);
  zones = null;
}

export function draw(force = false) {
  if (!zones || !store.state) return;
  const { run, live, timer } = store.state;
  const show = store.settings.sections;
  region(zones.picker, [sheets, run?.file, live.current], () => picker(run, live), force);
  region(zones.notice, [run?.file, live], () => notice(run, live), force);
  region(zones.hero, [run, timer, show.deaths], () => run ? hero(run, timer) : empty(live), force);
  region(zones.left, [run?.file, run?.data.steps, run?.data.current_step, run?.data.modules, run?.data.checklist,
    run?.data.chrono.splits, run?.data.chrono.best, run?.data.chrono.state, filter, revealed.size], () => run && [steps(run.data), checklist(run.data)], force);
  region(zones.right, [run?.file, run?.data.collectibles, run?.data.modules, run?.data.objectifs, run?.data.run, show],
    () => run && [counters(run.data), show.objectifs && objectifs(run.data), about(run)], force);
}

// ── Choix de la fiche ───────────────────────────────────────────────────────

function picker(run, live) {
  if (!sheets.some(s => s.file !== run?.file)) return null;
  const select = h('select', {
    id: 'fiche', onkeydown: () => { byKeyboard = true; }, onpointerdown: () => { byKeyboard = false; },
    onchange: e => { location.hash = e.target.value === live.current ? '#direct' : `#direct/${e.target.value}`; },
  },
  !run && h('option', { value: '', selected: true, disabled: true }, 'Choisis une fiche'),
  [...sheets].sort((a, b) => a.game.localeCompare(b.game, 'fr')).map(s => h('option', { value: s.file, selected: s.file === run?.file },
    `${s.game}, ${s.run.name}${s.file === live.current ? ' (en direct)' : ''}`)));
  return h('div', { class: 'picker' }, h('label', { htmlFor: 'fiche' }, 'Fiche affichée'), select);
}

// ── Bandeaux d'information ──────────────────────────────────────────────────

function notice(run, live) {
  if (live.unknown_category) {
    return h('div', { class: 'notice' },
      h('p', {}, 'Twitch affiche ', h('strong', {}, live.unknown_category), ", qui n'a pas encore de run."),
      h('div', { class: 'row' },
        h('a', { class: 'btn primary', href: `#ajouter/${encodeURIComponent(live.unknown_category)}` }, 'Ajouter ce jeu'),
        run && h('button', {
          class: 'btn', type: 'button',
          onclick: async () => { await attempt(() => call('/api/live/category', 'POST', { file: run.file }), 'Jeu associé'); refresh(); },
        }, `C'est ${run.data.game}`)));
  }
  if (run && run.file !== live.current) {
    return h('div', { class: 'notice' },
      h('p', {}, "Ce run n'est pas en direct : le chat et l'overlay ne le voient pas."),
      h('button', { class: 'btn primary', type: 'button', onclick: () => goLive(run.file) }, 'Passer en direct'));
  }
  return null;
}

export async function goLive(file) {
  await attempt(() => call('/api/live', 'POST', { file }), 'Run en direct');
  if (location.hash.startsWith('#direct/')) location.hash = '#direct';
  else refresh();
}

function empty(live) {
  if (live.unknown_category) return null;
  return h('div', { class: 'empty' },
    route(['story', 'story', 'boss', 'story', 'ending'], 0, { label: '' }),
    h('h1', {}, 'Aucun run en cours'),
    h('p', {}, 'Choisis un run dans tes jeux, ou ajoute le jeu que tu vas streamer.'),
    h('div', { class: 'row' },
      h('a', { class: 'btn primary big', href: '#ajouter' }, 'Ajouter un jeu'),
      h('a', { class: 'btn big', href: '#jeux' }, 'Voir mes jeux')));
}

// ── Le run en cours ─────────────────────────────────────────────────────────

function hero(run, timer) {
  const d = run.data, m = d.modules;
  const done = d.run.status === 'termine';
  return h('section', { class: 'hero', 'aria-label': 'Run en cours' },
    d.cover && h('div', { class: 'hero-art', style: { 'background-image': `url("${d.cover}")` } }),
    h('div', { class: `hero-main${d.cover ? '' : ' no-cover'}` },
      cover(d),
      h('div', { class: 'hero-text' },
        h('div', { class: 'hero-title' },
          h('h1', {}, d.game),
          h('p', {}, d.run.name, done && `, terminé le ${d.run.finished}`, timer > 0 && h('span', { class: 'timer' }, `Timer : ${formatTimer(timer)}`))),
        d.nightmare.active && !done && h('p', { class: 'nightmare' }, h('strong', {}, store.settings.chat.nightmare.label),
          d.nightmare.by && ` demandé par ${d.nightmare.by}`,
          h('button', { class: 'link', type: 'button', onclick: () => update('nightmare', false, 'Mode retiré') }, 'Retirer')),
        m.chrono ? chronoBlock(d) : m.steps ? stepBlock(d) : h('p', { class: 'now' }, progressText(run.progress))),
      h('div', { class: 'hero-side' },
        m.death && store.settings.sections.deaths && deathBlock(run),
        m.attempts && attemptBlock(d))),
    m.steps && d.steps.length > 0 && h('div', { class: 'hero-route' },
      route(d.steps, d.current_step, { onPick: i => update('current_step', i) }),
      h('p', {}, `${Math.min(d.current_step, d.steps.length)} sur ${d.steps.length}`)));
}

export function cover(d, extra = '') {
  if (!d.cover) return null;
  return h('img', { class: `cover ${extra}`, src: d.cover, alt: '', loading: 'lazy', onerror: e => e.target.remove() });
}

function progressText(p) {
  return p.total ? `${p.done} sur ${p.total} ${p.unit}` : 'Rien à suivre pour l’instant : ajoute des étapes, un compteur ou un objectif.';
}

function stepBlock(d) {
  const total = d.steps.length, i = d.current_step, step = d.steps[i], next = d.steps[i + 1];
  if (!total) return goForm('Où commences-tu ?', 'Tu n’as rien à préparer : écris où tu es, puis chaque endroit où tu arrives. Le parcours se dessine tout seul.');
  // Rien n'est prévu après, sauf la fin : le parcours se construit en jouant.
  const open = d.steps.at(-1).type === 'ending' ? next?.type === 'ending' : i >= total - 1;
  return [
    h('p', { class: `now ${step?.type || 'ending'}` }, step ? step.name : 'Parcours terminé'),
    step?.description && h('p', { class: 'now-desc' }, step.description),
    next && h('p', { class: 'then' }, 'Ensuite : ', next.name),
    open && goForm('Où vas-tu ensuite ?'),
    h('div', { class: 'row' },
      h('button', {
        class: `btn big${open ? '' : ' primary'}`, type: 'button', disabled: i >= total, data: { focus: 'suivante' },
        title: 'Raccourci : N', onclick: () => update('current_step', i + 1),
      }, open && !next ? 'J’ai fini le jeu' : step?.type === 'boss' ? 'Boss vaincu' : 'Étape suivante'),
      h('button', { class: 'btn big quiet', type: 'button', disabled: i === 0, onclick: () => update('current_step', i - 1) }, 'Revenir')),
  ];
}

// Gardés hors du bloc : une mort comptée dans le chat le redessine.
let goKind = 'story';
let goText = '';

function goForm(label, hint) {
  const input = h('input', {
    type: 'text', maxLength: 100, autocomplete: 'off', placeholder: 'Nom du lieu ou du boss', value: goText, data: { focus: 'ou-aller' },
    oninput: () => { goText = input.value; },
  });
  const kindZone = h('div', {});
  const pick = value => { goKind = value; kindZone.replaceChildren(kinds(value, v => { pick(v); input.focus(); })); };
  pick(goKind);
  return h('form', {
    class: 'go', onsubmit: async e => {
      e.preventDefault();
      const name = input.value.trim() || (goKind === 'ending' ? 'Fin' : '');
      if (!name) { input.focus(); return; }
      const kind = goKind;
      goKind = 'story';
      goText = '';
      input.disabled = true; // rend la zone à l'affichage, qui attend sinon la fin de la saisie
      const result = await runAction('go', { name, type: kind }, `Te voilà : ${name}`);
      if (!result) { goKind = kind; goText = name; input.disabled = false; input.focus(); return; }
      zones?.hero.querySelector('[data-focus="ou-aller"]')?.focus();
    },
  }, field(label, input, hint), h('div', { class: 'row' }, kindZone, h('button', { class: 'btn primary', type: 'submit' }, 'J’y suis')));
}

function chronoBlock(d) {
  const c = d.chrono, last = d.steps.length ? c.splits.length >= d.steps.length - 1 : true;
  const act = action => () => runAction('chrono', { action });
  const step = d.steps[c.splits.length];
  const buttons = {
    idle: [['start', 'Lancer le chrono', 'primary']],
    running: [['split', last ? 'Terminer' : 'Étape passée', 'primary'], ['pause', 'Pause', ''], ['undo', 'Annuler la dernière', 'quiet', !c.splits.length], ['reset', 'Abandonner', 'quiet']],
    paused: [['resume', 'Reprendre', 'primary'], ['reset', 'Abandonner', 'quiet']],
    finished: [['reset', 'Nouvel essai', 'primary'], ['undo', 'Annuler la fin', 'quiet']],
  }[c.state];
  return [
    h('div', { class: `chrono ${c.state}`, id: 'chrono', role: 'timer', 'aria-label': 'Chrono' }),
    h('p', { class: 'then' },
      c.state === 'running' && step ? `En cours : ${step.name}`
        : c.state === 'finished' ? (c.best?.total === c.splits.at(-1) ? 'Nouveau record !' : `Record : ${formatMs(c.best?.total, true)}`)
          : c.best ? `Record : ${formatMs(c.best.total, true)}` : 'Pas encore de record'),
    h('div', { class: 'row' }, buttons.map(([action, label, kind, disabled]) => h('button', {
      class: `btn big ${kind}`, type: 'button', disabled, data: { focus: `chrono-${action}` }, onclick: act(action),
      title: ['start', 'split', 'resume'].includes(action) ? 'Raccourci : espace' : '',
    }, label))),
  ];
}

function tick() {
  const el = document.getElementById('chrono');
  const c = store.state?.run?.data.chrono;
  if (el && c) drawTime(el, formatMs(chronoElapsed(c), true));
  frame = requestAnimationFrame(tick);
}

function deathBlock(run) {
  const act = action => runAction('death', { action });
  return h('div', { class: 'deaths' },
    h('p', { class: 'deaths-count', 'aria-live': 'polite' }, run.deaths),
    h('p', { class: 'deaths-label' }, run.deaths > 1 ? 'morts' : 'mort'),
    h('div', { class: 'row' },
      h('button', { class: 'btn', type: 'button', disabled: !run.deaths, 'aria-label': 'Enlever une mort', onclick: () => act('decrement') }, '−'),
      h('button', { class: 'btn danger big', type: 'button', title: 'Raccourci : M', data: { focus: 'mort' }, onclick: () => act('increment') }, 'Mort +1')),
    run.deaths > 0 && h('button', {
      class: 'link', type: 'button',
      onclick: () => confirmDialog('Remettre les morts à zéro ?', `Le compteur de ce run est à ${run.deaths}.`, 'Remettre à zéro', () => act('reset')),
    }, 'Remettre à zéro'));
}

function attemptBlock(d) {
  const a = d.attempts, best = Math.max(a.best_step, d.current_step);
  return h('div', { class: 'attempts' },
    h('p', {}, h('strong', {}, a.count), a.count > 1 ? ' essais' : ' essai'),
    d.steps.length > 0 && best > 0 && h('p', { class: 'hint' }, `Le plus loin : ${d.steps[best]?.name || 'la fin'}`),
    !d.modules.chrono && h('button', { class: 'btn', type: 'button', onclick: () => runAction('attempt', {}, 'Nouvel essai') }, 'Nouvel essai'));
}

// ── Étapes ──────────────────────────────────────────────────────────────────

function steps(d) {
  if (!d.modules.steps) return null;
  const c = d.chrono, timed = d.modules.chrono, bestSplits = c.best?.splits || [];
  return h('section', {},
    h('div', { class: 'section-head' },
      h('h2', {}, 'Parcours'),
      h('button', { class: 'btn small', type: 'button', onclick: () => editSteps(d) }, d.steps.length ? 'Modifier les étapes' : 'Ajouter des étapes')),
    d.steps.length ? h('ol', { class: 'steps', data: { scroll: 'etapes' } }, d.steps.map((s, i) => {
      const split = c.splits[i], delta = split !== undefined && bestSplits[i] !== undefined ? split - bestSplits[i] : null;
      const state = i < d.current_step ? 'done' : i === d.current_step ? 'here' : '';
      return h('li', { class: `${s.type} ${state}` },
        h('span', { class: 'mark' }),
        h('span', { class: 'step-name' }, s.name),
        timed && delta !== null && c.state !== 'idle' && h('span', { class: `delta ${delta <= 0 ? 'ahead' : 'behind'}` }, formatDelta(delta)),
        timed && h('span', { class: 'split' }, formatMs(split ?? bestSplits[i])));
    })) : h('p', { class: 'hint' }, `Les étapes dessinent ton parcours ici, dans le chat avec ${command('step')} et dans l’overlay.`));
}

function editSteps(d) {
  if (d.modules.chrono && ['running', 'paused'].includes(d.chrono.state)) {
    toast('Remets le chrono à zéro avant de modifier les étapes.', 'error');
    return;
  }
  const editor = stepEditor(d.steps, d.current_step > 0 ? d.steps[d.current_step]?.id : null);
  const dialog = openDialog('Étapes du parcours', close => h('form', {
    onsubmit: async e => {
      e.preventDefault();
      if (await update('steps', editor.value(), 'Étapes enregistrées')) close();
    },
  }, editor.el, saveRow(close)));
  // Un Échap de trop effacerait toute la saisie : le premier prévient.
  let warned = false;
  dialog.addEventListener('cancel', e => {
    if (warned || !editor.changed()) return;
    e.preventDefault();
    warned = true;
    toast('Tes étapes ne sont pas enregistrées. Refais Échap pour les abandonner.', 'error');
  });
  editor.focus();
}

const saveRow = (close, label = 'Enregistrer') => h('div', { class: 'row end' },
  h('button', { class: 'btn', type: 'button', onclick: close }, 'Annuler'),
  h('button', { class: 'btn primary', type: 'submit' }, label));

// ── Succès Steam ────────────────────────────────────────────────────────────

function checklist(d) {
  if (!d.modules.checklist) return null;
  const refreshButton = d.steam_appid && h('button', {
    class: 'btn small', type: 'button', onclick: async e => {
      e.target.disabled = true;
      await loadSteam({});
      e.target.disabled = false;
    },
  }, 'Actualiser depuis Steam');
  const linkButton = !d.steam_appid && h('button', {
    class: 'btn small', type: 'button', onclick: () => pickSteamGame(d.game, g => loadSteam({ appid: g.appid })),
  }, 'Trouver le jeu sur Steam');
  const lists = Object.entries(d.checklist);
  if (!lists.length) {
    return h('section', {}, h('div', { class: 'section-head' }, h('h2', {}, 'Succès'), refreshButton || linkButton),
      h('p', { class: 'hint' }, d.steam_appid ? 'Pas encore chargés.' : 'Relie ce jeu à Steam pour afficher la liste de ses succès. Aucun compte n’est nécessaire.'));
  }
  return lists.map(([key, list]) => {
    const done = list.items.filter(i => i.done).length;
    const visible = { tout: () => true, reste: i => !i.done, fait: i => i.done }[filter];
    const old = d.steam_appid && list.items.some(i => i.icon === undefined);
    return h('section', {},
      h('div', { class: 'section-head' }, h('h2', {}, list.label), h('p', { class: 'count' }, `${done} sur ${list.items.length}`), refreshButton || linkButton),
      old && h('p', { class: 'hint' }, 'Clique sur « Actualiser depuis Steam » pour afficher les images et toutes les descriptions.'),
      h('div', { class: 'segments', role: 'group', 'aria-label': 'Filtrer' },
        [['tout', 'Tous'], ['reste', 'À débloquer'], ['fait', 'Débloqués']].map(([value, label]) => h('button', {
          type: 'button', 'aria-pressed': String(filter === value), onclick: () => { filter = value; draw(); },
        }, label))),
      h('ul', { class: 'checks', data: { scroll: `succes-${key}` } }, list.items.map((item, i) => visible(item) && achievement(d, item, `checklist.${key}.items.${i}.done`))));
  });
}

async function loadSteam(payload) {
  const result = await runAction('steam', payload);
  if (result) toast(result.note || 'Succès mis à jour');
}

// La même image resert à chaque redessin : recréée, elle clignoterait.
function picture(id, appid, name) {
  if (!name) return null;
  const key = `${id} ${name}`;
  if (!pictures.has(key)) {
    pictures.set(key, h('img', {
      src: `https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/${appid}/${name}`,
      alt: '', loading: 'lazy', width: 48, height: 48,
    }));
  }
  return pictures.get(key);
}

function achievement(d, item, path) {
  const id = `${store.state.run.file} ${path}`;
  // Un succès caché raconte souvent l'histoire : c'est au streamer de choisir.
  const secret = item.hidden && item.desc && !item.done && !revealed.has(id);
  return h('li', { class: 'achievement' },
    picture(id, d.steam_appid, (item.done ? item.icon : item.icon_gray) || item.icon),
    h('div', {},
      toggle(item.name, item.done, v => update(path, v), !secret && item.desc),
      secret && h('button', { class: 'link', type: 'button', 'aria-label': `Voir la description de ${item.name}`, onclick: () => { revealed.add(id); draw(); } }, 'Succès caché, voir la description')));
}

// ── Compteurs ───────────────────────────────────────────────────────────────

function counters(d) {
  if (!d.modules.collectibles) return null;
  return h('section', {},
    h('div', { class: 'section-head' }, h('h2', {}, 'Compteurs'),
      h('button', { class: 'btn small', type: 'button', onclick: addCounter }, 'Ajouter')),
    Object.keys(d.collectibles).length === 0 && h('p', { class: 'hint' }, `Boss, artefacts, cœurs… Dans le chat, un modérateur écrit ${command('add')} suivi du nom du compteur.`),
    h('ul', { class: 'counters' }, Object.entries(d.collectibles).map(([key, c]) => h('li', {},
      h('div', { class: 'counter-top' },
        h('span', { class: 'counter-name' }, c.icon && `${c.icon} `, c.label),
        h('span', { class: 'counter-value' }, c.current, h('small', {}, ` sur ${c.total}`)),
        h('button', { class: 'btn square', type: 'button', disabled: c.current <= 0, 'aria-label': `${c.label} : enlever 1`, onclick: () => update(`collectibles.${key}.current`, c.current - 1) }, '−'),
        h('button', { class: 'btn square', type: 'button', disabled: c.current >= c.total, 'aria-label': `${c.label} : ajouter 1`, data: { focus: `plus-${key}` }, onclick: () => update(`collectibles.${key}.current`, c.current + 1) }, '+')),
      h('div', { class: 'bar' }, h('span', { style: { width: `${c.total ? c.current / c.total * 100 : 0}%` } })),
      h('div', { class: 'counter-foot' },
        h('input', {
          type: 'text', class: 'inline', value: c.current_name || '', placeholder: 'Prochain…', 'aria-label': `Prochain ${c.label}`,
          onchange: e => update(`collectibles.${key}.current_name`, e.target.value, 'Enregistré'),
        }),
        h('button', {
          class: 'link', type: 'button',
          onclick: () => confirmDialog(`Supprimer le compteur ${c.label} ?`, 'Son total sera perdu.', 'Supprimer', () => update(`collectibles.${key}`, null)),
        }, 'Supprimer'))))));
}

function addCounter() {
  const label = h('input', { type: 'text', maxLength: 40, required: true, placeholder: 'Boss' });
  const total = h('input', { type: 'number', min: 1, max: 9999, required: true, placeholder: '22' });
  const icon = h('input', { type: 'text', maxLength: 8, placeholder: '👹' });
  openDialog('Nouveau compteur', close => h('form', {
    onsubmit: async e => {
      e.preventDefault();
      if (await runAction('counter', { label: label.value, total: Number(total.value), icon: icon.value }, 'Compteur ajouté')) close();
    },
  }, field('Nom', label), field('Total à atteindre', total), field('Icône (facultatif)', icon, 'Un emoji, affiché dans le chat.'), saveRow(close, 'Ajouter')));
}

// ── Objectifs ───────────────────────────────────────────────────────────────

function objectifs(d) {
  const save = (list, message) => update('objectifs', list, message);
  const input = h('input', { type: 'text', maxLength: 200, placeholder: 'Nouvel objectif…', 'aria-label': 'Nouvel objectif' });
  return h('section', {},
    h('div', { class: 'section-head' }, h('h2', {}, 'Objectifs')),
    h('ul', { class: 'checks' }, d.objectifs.map((o, i) => h('li', {},
      toggle(o.name, o.done, v => update(`objectifs.${i}.done`, v), o.desc),
      h('button', { class: 'link', type: 'button', 'aria-label': `Supprimer ${o.name}`, onclick: () => save(d.objectifs.filter((_, j) => j !== i)) }, 'Supprimer')))),
    h('form', {
      class: 'row', onsubmit: async e => {
        e.preventDefault();
        if (!input.value.trim()) return;
        const list = [...d.objectifs, { name: input.value, desc: '', done: false }];
        input.blur();
        await save(list, 'Objectif ajouté');
      },
    }, input, h('button', { class: 'btn', type: 'submit' }, 'Ajouter')));
}

// ── Réglages du run ─────────────────────────────────────────────────────────

function about(run) {
  const d = run.data, done = d.run.status === 'termine';
  return h('section', { class: 'about' },
    h('div', { class: 'section-head' }, h('h2', {}, 'Ce run')),
    h('div', { class: 'row' },
      done ? h('button', { class: 'btn', type: 'button', onclick: () => update('run.status', 'en_cours', 'Run repris') }, 'Reprendre ce run')
        : h('button', { class: 'btn', type: 'button', onclick: () => finish(run) }, 'Terminer le run'),
      h('button', { class: 'btn quiet', type: 'button', onclick: () => editRun(run) }, 'Modifier'),
      h('button', { class: 'link', type: 'button', onclick: () => resetSheet(run) }, 'Remettre la fiche à zéro'),
      h('button', { class: 'link', type: 'button', onclick: () => removeSheet({ file: run.file, live: run.file === store.state.live.current, ...d }, () => { location.hash = '#jeux'; }) }, 'Supprimer la fiche')));
}

export function removeSheet({ file, game, run, live }, done) {
  confirmDialog('Supprimer cette fiche ?',
    `${game}, ${run.name}. ${live ? 'Elle est en direct : ton overlay n’affichera plus de jeu. ' : ''}L’historique de ta chaîne reste, et tu peux restaurer la fiche depuis la corbeille, dans la page Jeux.`,
    'Supprimer', async () => { if (await attempt(() => call(`/api/game/${file}`, 'DELETE'), 'Fiche supprimée')) done(); });
}

function resetSheet(run) {
  const d = run.data, best = d.chrono.best, options = {};
  const unlocked = Object.values(d.checklist).flatMap(l => l.items).filter(i => i.done).length;
  const option = (key, label, hint) => toggle(label, false, v => { options[key] = v; }, hint);
  openDialog('Remettre la fiche à zéro ?', close => h('form', {
    onsubmit: async e => {
      e.preventDefault();
      if (await runAction('reset', options, 'Fiche remise à zéro')) close();
    },
  },
  h('p', {}, `${d.game}, ${d.run.name} repart du début : étapes, compteurs, objectifs cochés, essais, et les morts (${run.deaths}).`),
  h('p', { class: 'hint' }, 'Tes listes et tes réglages restent, l’historique de ta chaîne aussi. Une copie de la fiche, sans les morts, part dans la corbeille de la page Jeux.'),
  unlocked > 0 && option('achievements', `Décocher aussi les succès débloqués (${unlocked})`, d.steam_appid && '« Actualiser depuis Steam » les recoche.'),
  best && option('record', `Effacer aussi le record (${formatMs(best.total)}) et les meilleurs temps`),
  h('div', { class: 'row end' },
    h('button', { class: 'btn', type: 'button', onclick: close }, 'Annuler'),
    h('button', { class: 'btn danger', type: 'submit' }, 'Remettre à zéro'))));
}

function finish(run) {
  const d = run.data;
  const completion = h('input', { type: 'text', value: d.run.name, maxLength: 60 });
  const deaths = h('input', { type: 'number', min: 0, value: run.deaths });
  const sessions = h('input', { type: 'number', min: 0, value: Math.max(1, d.run.days.length) });
  const started = h('input', { type: 'text', value: d.run.created || d.run.days[0] || '', placeholder: 'JJ/MM/AAAA' });
  openDialog(`Terminer ${d.game} ?`, close => h('form', {
    onsubmit: async e => {
      e.preventDefault();
      const ok = await runAction('finish', {
        completion: completion.value, deaths: Number(deaths.value), sessions: Number(sessions.value), started: started.value.trim(),
      }, 'Run terminé, bravo !');
      if (ok) { close(); refresh(); }
    },
  }, h('p', {}, "Il rejoint l'historique de ta chaîne. Vérifie les chiffres :"),
  h('div', { class: 'grid2' }, field('Type de run', completion), field('Commencé le', started), field('Morts', deaths), field('Sessions', sessions, 'Compté d’après les jours où tu as avancé.')),
  saveRow(close, 'Terminer le run')));
}

function editRun(run) {
  const d = run.data;
  const name = h('input', { type: 'text', value: d.run.name, maxLength: 60 });
  openDialog('Modifier ce run', close => h('form', {
    onsubmit: async e => { e.preventDefault(); if (await update('run.name', name.value, 'Nom enregistré')) close(); },
  },
  field('Nom du run', name),
  h('fieldset', {}, h('legend', {}, "Ce qui s'affiche"),
    Object.entries(catalog.modules).map(([key, label]) => toggle(label, d.modules[key], async (v, box) => { if (!await update(`modules.${key}`, v)) box.checked = !v; }))),
  saveRow(close)));
}

// ── Raccourcis clavier ──────────────────────────────────────────────────────

function shortcuts(e) {
  if (e.repeat || e.ctrlKey || e.metaKey || e.altKey || document.querySelector('dialog[open]')) return;
  if (e.target.matches('input, textarea, select, button, a')) return;
  const run = store.state?.run;
  if (!run) return;
  const { modules, chrono, current_step: i, steps: list } = run.data;
  const key = e.key.toLowerCase();
  if (key === 'm' && modules.death) runAction('death', { action: 'increment' });
  else if (key === 'n' && modules.steps && !modules.chrono && i < list.length) update('current_step', i + 1);
  else if (key === ' ' && modules.chrono) {
    const action = { idle: 'start', running: 'split', paused: 'resume' }[chrono.state];
    if (!action) { toast('Clique sur « Nouvel essai » pour repartir.'); return; }
    runAction('chrono', { action });
  } else return;
  e.preventDefault();
}
