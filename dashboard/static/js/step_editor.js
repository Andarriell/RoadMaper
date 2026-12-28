import { h } from './dom.js';
import { KIND } from './route.js';

const EXAMPLE = { story: 'Manoir des Baker', boss: 'Jack Baker', ending: 'Fin' };
const NAME_MAX = 100;

// Éditeur du parcours, partagé par la création d'un run et la page En direct.
// Il travaille sur une copie : l'ordre des lignes à l'écran fait foi, et rien
// n'est enregistré tant que la page n'a pas lu value().
export function stepEditor(steps = [], currentId = null) {
  const rows = new Map(); // ligne à l'écran -> étape
  const list = h('ol', { class: 'steps edit' });
  const empty = h('p', { class: 'hint' }, 'Ton parcours apparaîtra ici, étape par étape. Tu as déjà une liste ? Colle-la dans le champ, une étape par ligne.');
  const help = h('p', { class: 'hint' }, 'Clique sur une étape pour la renommer ou la supprimer. Glisse la poignée pour la déplacer.');
  const status = h('p', { class: 'visually-hidden', role: 'status' });

  // ── Ajouter ───────────────────────────────────────────────────────────────

  let kind = 'story';
  const kindZone = h('div', {});
  const input = h('input', {
    type: 'text', maxLength: NAME_MAX, autocomplete: 'off', 'aria-label': 'Nom de l’étape à ajouter',
    onkeydown: e => {
      if (e.key !== 'Enter' || e.isComposing) return;
      e.preventDefault(); // l'éditeur est dans un formulaire : ne pas l'envoyer
      submit();
    },
    onpaste: e => {
      const lines = pastedSteps(e.clipboardData.getData('text'));
      if (lines.length < 2) return;
      e.preventDefault();
      lines.forEach(name => append({ name, type: 'story', description: '' }));
      say(`${lines.length} étapes ajoutées`);
    },
  });

  function pick(value) {
    kind = value;
    input.placeholder = EXAMPLE[kind];
    kindZone.replaceChildren(kinds(kind, v => { pick(v); input.focus(); }));
  }

  function submit() {
    // « Fin » se passe de nom : le bouton suffit.
    const name = input.value.trim() || (kind === 'ending' ? KIND.ending : '');
    if (name) {
      append({ name, type: kind, description: '' });
      say(`${name} ajoutée`);
      input.value = '';
      pick('story');
    }
    input.focus();
  }

  function append(step) {
    const li = row(step), last = list.lastElementChild;
    // Le jeu continue avant sa fin : la suite se range devant l'étape « Fin ».
    if (step.type !== 'ending' && rows.get(last)?.type === 'ending') last.before(li);
    else list.append(li);
    refresh();
    reveal(li);
  }

  // ── Une ligne ─────────────────────────────────────────────────────────────

  function row(step) {
    // Le nom du boss n'est gardé à part que s'il diffère de celui de l'étape :
    // sinon il resterait à l'ancien nom après un renommage.
    const copy = { ...step };
    if (copy.boss === copy.name) delete copy.boss;
    const li = h('li', {});
    rows.set(li, copy);
    show(li);
    return li;
  }

  function show(li) {
    const step = rows.get(li), here = currentId !== null && step.id === currentId;
    li.className = `${step.type}${here ? ' here' : ''}`;
    li.replaceChildren(
      h('button', {
        class: 'grip', type: 'button', title: 'Glisse pour déplacer, ou utilise les flèches haut et bas',
        'aria-label': `Déplacer ${step.name}`, onpointerdown: e => drag(e, li), onkeydown: e => {
          const up = e.key === 'ArrowUp';
          if (!up && e.key !== 'ArrowDown') return;
          e.preventDefault();
          move(li, up);
          reveal(li);
          sayPlace(li);
        },
      }),
      h('span', { class: 'mark' }),
      h('button', { class: 'step-name', type: 'button', title: 'Modifier', onclick: () => edit(li) },
        h('span', {}, step.name),
        h('small', {}, [here && 'en cours', step.boss && step.type === 'boss' && `boss : ${step.boss}`, step.description].filter(Boolean).join(', '))),
    );
  }

  function edit(li) {
    const step = rows.get(li), before = { ...step };
    const close = () => { show(li); li.querySelector('.step-name').focus(); };
    const text = (key, label, max, extra = {}) => h('input', {
      type: 'text', value: step[key] || '', maxLength: max, 'aria-label': label, placeholder: label, autocomplete: 'off',
      oninput: e => { step[key] = e.target.value.trim(); }, ...extra,
    });
    const name = text('name', 'Nom de l’étape', NAME_MAX, {
      // Une étape sans nom serait refusée à l'enregistrement : on garde l'ancien.
      oninput: e => { step.name = e.target.value.trim() || before.name; },
    });
    const kindRow = h('div', {});
    const drawKinds = () => kindRow.replaceChildren(kinds(step.type, value => {
      step.type = value;
      drawKinds();
      kindRow.querySelector('[aria-pressed=true]').focus();
    }));
    drawKinds();
    li.replaceChildren(h('div', {
      class: 'step-form', onkeydown: e => {
        if (e.key === 'Escape') Object.assign(step, before);
        else if (e.key !== 'Enter' || e.isComposing || !e.target.matches('input')) return;
        e.preventDefault(); // Échap ferme la ligne, pas toute la fenêtre
        close();
      },
    },
    kindRow, name, text('description', 'Description (facultatif)', 300),
    before.boss && h('label', {}, 'Nom du boss dans le chat', text('boss', 'Nom du boss dans le chat', NAME_MAX)),
    h('div', { class: 'row' },
      h('button', { class: 'btn small', type: 'button', onclick: close }, 'Terminé'),
      h('button', { class: 'link', type: 'button', onclick: () => remove(li) }, 'Supprimer'))));
    reveal(li);
    name.focus();
    name.select();
  }

  function remove(li) {
    const { name } = rows.get(li), next = li.nextElementSibling || li.previousElementSibling;
    rows.delete(li);
    li.remove();
    refresh();
    say(`${name} supprimée`);
    (next?.querySelector('.step-name') || input).focus();
  }

  // ── Déplacer ──────────────────────────────────────────────────────────────

  // C'est la voisine qui change de côté : la ligne déplacée ne quitte jamais la
  // page, elle garde donc le focus du clavier et la capture de la souris.
  function move(li, up) {
    if (up) li.previousElementSibling && li.after(li.previousElementSibling);
    else li.nextElementSibling && li.before(li.nextElementSibling);
  }

  function drag(event, li) {
    if (event.button !== 0) return;
    const grip = event.currentTarget, middle = el => { const b = el.getBoundingClientRect(); return b.top + b.height / 2; };
    let y = event.clientY, dragging = true;
    grip.setPointerCapture(event.pointerId);
    grip.onpointermove = e => { y = e.clientY; };
    grip.onlostpointercapture = () => {
      dragging = false;
      grip.onpointermove = grip.onlostpointercapture = null;
      li.classList.remove('moving');
      sayPlace(li);
    };
    li.classList.add('moving');
    // À chaque image, et pas seulement quand la souris bouge : la liste doit
    // continuer à défiler quand on reste au bord.
    const follow = () => {
      if (!dragging || !li.isConnected) return;
      const box = list.getBoundingClientRect(), up = li.previousElementSibling, down = li.nextElementSibling;
      if (y < box.top + 20) list.scrollTop -= 7;
      else if (y > box.bottom - 20) list.scrollTop += 7;
      if (up && y < middle(up)) move(li, true);
      else if (down && y > middle(down)) move(li, false);
      requestAnimationFrame(follow);
    };
    follow();
  }

  // ── Affichage ─────────────────────────────────────────────────────────────

  function refresh() {
    empty.hidden = rows.size > 0;
    list.hidden = help.hidden = rows.size === 0;
  }
  const reveal = li => li.scrollIntoView({ block: 'nearest' });
  const say = text => { status.textContent = text; };
  const sayPlace = li => say(`${rows.get(li).name}, position ${[...list.children].indexOf(li) + 1} sur ${rows.size}`);
  const read = () => [...list.children].map(li => rows.get(li));

  list.append(...steps.map(row));
  pick('story');
  refresh();
  const start = JSON.stringify(read());

  return {
    el: h('div', { class: 'step-editor' }, list, empty,
      h('div', { class: 'step-add' }, kindZone,
        h('div', { class: 'row' }, input, h('button', { class: 'btn', type: 'button', onclick: submit }, 'Ajouter'))),
      help, status),
    // Un nom tapé sans avoir fait Entrée compte aussi : il serait perdu sans bruit.
    value() { if (input.value.trim()) submit(); return read(); },
    changed: () => input.value.trim() !== '' || JSON.stringify(read()) !== start,
    focus() {
      const here = list.querySelector('.here');
      if (here) list.scrollTop = here.offsetTop - list.offsetTop - list.clientHeight / 2;
      input.focus();
    },
  };
}

export function kinds(value, onpick) {
  return h('div', { class: 'segments kinds', role: 'group', 'aria-label': 'Type d’étape' },
    Object.entries(KIND).map(([key, label]) => h('button', {
      type: 'button', class: key, 'aria-pressed': String(key === value), onclick: () => onpick(key),
    }, h('span', { class: 'mark' }), label)));
}

// Liste copiée d'une soluce : une étape par ligne, sans ses puces ni ses numéros.
function pastedSteps(text) {
  return text.split(/\r?\n/).map(line => line.replace(/^\s*(?:[-*•–]|\d+[.)])\s+/, '').trim().slice(0, NAME_MAX)).filter(Boolean);
}
