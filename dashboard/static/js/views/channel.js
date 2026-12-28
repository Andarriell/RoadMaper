import { field, h, openDialog, region } from '../dom.js';
import { attempt, call } from '../api.js';
import { command, refresh, store } from '../store.js';
import { formatMs } from '../time.js';

const STATS = {
  games_finished: 'Jeux terminés', games_100: 'Finis à 100 %', bosses_defeated: 'Boss vaincus',
  total_deaths: 'Morts', stream_hours: 'Heures de stream',
};
const STATUS = { prevu: 'Prévu', en_cours: 'En cours', termine: 'Terminé' };

let zones = null;

export function enter(main) {
  zones = Object.fromEntries(['career', 'roadmap', 'legacy'].map(k => [k, h('section', { class: `zone-${k}` })]));
  main.append(h('div', { class: 'page-head' }, h('h1', {}, 'Ma chaîne')), zones.career,
    h('div', { class: 'below even' }, zones.roadmap, zones.legacy));
  draw();
}

export function leave() { zones = null; }

export function draw() {
  if (!zones || !store.state) return;
  const { career, roadmap: r, legacy: l } = store.state, show = store.settings.sections;
  region(zones.career, [career, show.career], () => show.career && careerView(career));
  region(zones.roadmap, [r, show.roadmap], () => show.roadmap && roadmap(r.games));
  region(zones.legacy, [l, show.legacy], () => show.legacy && legacy(l.runs));
}

// ── Carrière ────────────────────────────────────────────────────────────────

const saveCareer = async (name, value) => {
  await attempt(() => call('/api/career', 'POST', { field: name, value }), 'Enregistré');
  refresh();
};

function careerView(career) {
  return [
    h('p', { class: 'hint' }, `Ces chiffres répondent à ${command('carriere')} dans le chat. Clique dessus pour les corriger ; terminer un run les met à jour tout seul.`),
    h('ul', { class: 'stats' }, Object.entries(STATS).map(([key, label]) => h('li', {}, h('label', {},
      h('input', { type: 'number', min: 0, value: career[key], onchange: e => saveCareer(key, Math.max(0, Math.floor(Number(e.target.value) || 0))) }),
      h('span', {}, label))))),
    h('div', { class: 'grid2' },
      field('En stream depuis', h('input', { type: 'text', maxLength: 100, value: career.started, placeholder: '2022', onchange: e => saveCareer('started', e.target.value) })),
      field('Projet du moment', h('input', { type: 'text', maxLength: 100, value: career.current_project, placeholder: 'Darksiders à 100 %', onchange: e => saveCareer('current_project', e.target.value) }))),
  ];
}

// ── Jeux prévus ─────────────────────────────────────────────────────────────

function roadmap(games) {
  const save = async list => { await attempt(() => call('/api/roadmap', 'POST', { games: list }), 'Enregistré'); refresh(); };
  const name = h('input', { type: 'text', maxLength: 100, placeholder: 'Nom du jeu', 'aria-label': 'Nom du jeu' });
  const kind = h('input', { type: 'text', maxLength: 40, placeholder: 'Type de run', 'aria-label': 'Type de run' });
  return [
    h('div', { class: 'section-head' }, h('h2', {}, 'Jeux prévus')),
    h('ul', { class: 'plans' }, games.map((g, i) => h('li', { class: g.status },
      h('select', {
        'aria-label': `Statut de ${g.name}`,
        onchange: e => save(games.map((x, j) => j === i ? { ...x, status: e.target.value } : x)),
      }, Object.entries(STATUS).map(([v, l]) => h('option', { value: v, selected: g.status === v }, l))),
      h('span', { class: 'plan-name' }, g.name, g.type && h('small', {}, g.type)),
      i > 0 && h('button', { class: 'link', type: 'button', 'aria-label': `Monter ${g.name}`, onclick: () => { const l = [...games]; [l[i - 1], l[i]] = [l[i], l[i - 1]]; save(l); } }, 'Monter'),
      h('button', { class: 'link', type: 'button', 'aria-label': `Retirer ${g.name}`, onclick: () => save(games.filter((_, j) => j !== i)) }, 'Retirer')))),
    !games.length && h('p', { class: 'hint' }, `Note ici les jeux que tu comptes faire. Le chat les voit avec ${command('roadmap')}.`),
    h('form', {
      class: 'row', onsubmit: e => {
        e.preventDefault();
        if (!name.value.trim()) return;
        document.activeElement.blur();
        save([...games, { name: name.value, type: kind.value, status: 'prevu' }]);
      },
    }, name, kind, h('button', { class: 'btn', type: 'submit' }, 'Ajouter')),
  ];
}

// ── Runs terminés ───────────────────────────────────────────────────────────

function legacy(runs) {
  return [
    h('div', { class: 'section-head' }, h('h2', {}, 'Runs terminés'),
      h('button', { class: 'btn small', type: 'button', onclick: addOld }, 'Ajouter un ancien run')),
    runs.length ? h('ul', { class: 'finished-runs' }, [...runs].reverse().map(r => h('li', {},
      h('strong', {}, r.game), h('span', {}, r.completion),
      h('p', {}, [`du ${r.started} au ${r.finished}`, r.time_ms != null && `en ${formatMs(r.time_ms)}`, `${r.deaths} ${r.deaths > 1 ? 'morts' : 'mort'}`, `${r.sessions} ${r.sessions > 1 ? 'sessions' : 'session'}`].filter(Boolean).join(', ')))))
      : h('p', { class: 'hint' }, `Quand tu termineras un run, il apparaîtra ici et dans ${command('legacy')}.`),
  ];
}

function addOld() {
  const inputs = {
    game: h('input', { type: 'text', required: true, maxLength: 100 }),
    completion: h('input', { type: 'text', required: true, maxLength: 60, placeholder: '100 %, Histoire…' }),
    started: h('input', { type: 'text', required: true, placeholder: 'JJ/MM/AAAA', pattern: '\\d{2}/\\d{2}/\\d{4}' }),
    deaths: h('input', { type: 'number', min: 0, value: 0 }),
    sessions: h('input', { type: 'number', min: 0, value: 1 }),
  };
  openDialog('Ajouter un ancien run', close => h('form', {
    onsubmit: async e => {
      e.preventDefault();
      const payload = Object.fromEntries(Object.entries(inputs).map(([k, el]) => [k, el.type === 'number' ? Number(el.value) : el.value]));
      if (await attempt(() => call('/api/legacy', 'POST', payload), 'Run ajouté')) { close(); refresh(); }
    },
  }, field('Jeu', inputs.game), h('div', { class: 'grid2' }, field('Type de run', inputs.completion), field('Commencé le', inputs.started),
    field('Morts', inputs.deaths), field('Sessions', inputs.sessions)),
  h('div', { class: 'row end' }, h('button', { class: 'btn', type: 'button', onclick: close }, 'Annuler'), h('button', { class: 'btn primary', type: 'submit' }, 'Ajouter'))));
}
