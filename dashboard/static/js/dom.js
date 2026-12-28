// Construit des éléments sans jamais passer par innerHTML : un texte venu du
// chat ou d'une fiche partagée reste du texte, il ne peut pas devenir du code.
export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key.startsWith('on')) el.addEventListener(key.slice(2), value);
    else if (key === 'class') el.className = value;
    else if (key === 'style') Object.entries(value).forEach(([k, v]) => el.style.setProperty(k, v));
    else if (key === 'data') Object.assign(el.dataset, value);
    else if (key in el && !['list', 'form', 'width', 'height'].includes(key)) el[key] = value;
    else el.setAttribute(key, value === true ? '' : value);
  }
  add(el, children);
  return el;
}

function add(el, children) {
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : typographie(String(child)));
  }
}

// Espaces insécables du français, pour qu'un « ou un ? ne finisse pas seul en
// bout de ligne.
const typographie = text => text.replace(/« /g, '«\u00a0').replace(/ ([»:;?!%])/g, '\u00a0$1');

// Remplace le contenu d'une zone seulement si ses données ont changé, sans
// interrompre une saisie en cours ni faire remonter les listes défilantes.
const drawn = new WeakMap();
export function region(el, data, render, force = false) {
  const key = JSON.stringify(data);
  if (!force && drawn.get(el) === key) return;
  const active = document.activeElement;
  // Une case garde le focus après le clic, mais il n'y a rien à y perdre.
  const typing = el.contains(active) && active.matches('input:not([type=checkbox]), textarea, select');
  if (!force && typing) return;
  const scrolls = [...el.querySelectorAll('[data-scroll]')].map(s => [s.dataset.scroll, s.scrollTop]);
  const focusKey = el.contains(active) ? active.dataset.focus : null;
  el.replaceChildren();
  add(el, [render()]);
  drawn.set(el, key);
  if (!scrolls.length) {
    // Premier affichage : la liste s'ouvre sur l'élément en cours.
    const here = el.querySelector('[data-scroll] > .here');
    if (here) here.parentElement.scrollTop = here.offsetTop - here.parentElement.offsetTop - here.offsetHeight * 2;
  }
  for (const [name, top] of scrolls) {
    const target = el.querySelector(`[data-scroll="${name}"]`);
    if (target) target.scrollTop = top;
  }
  if (focusKey) el.querySelector(`[data-focus="${CSS.escape(focusKey)}"]`)?.focus({ preventScroll: true });
}

export function toast(message, kind = '') {
  const box = document.getElementById('toasts');
  const el = h('div', { class: `toast ${kind}` }, message);
  box.append(el);
  // Repasse devant une fenêtre ouverte entre-temps : son voile cacherait le message.
  if (box.showPopover) { box.hidePopover(); box.showPopover(); }
  while (box.children.length > 3) box.firstChild.remove();
  setTimeout(() => el.remove(), Math.max(kind === 'error' ? 6000 : 2400, message.length * 60)); // le temps de lire
}

// Boîte de dialogue native : le navigateur gère le focus et la touche Échap.
export function openDialog(title, build) {
  const dialog = h('dialog', { class: 'dialog', onclose: () => dialog.remove() });
  dialog.append(h('h2', {}, title));
  add(dialog, [build(() => dialog.close())]);
  document.body.append(dialog);
  dialog.showModal();
  return dialog;
}

export function confirmDialog(title, text, action, run) {
  openDialog(title, close => [
    h('p', {}, text),
    h('div', { class: 'row end' },
      h('button', { class: 'btn', type: 'button', onclick: close }, 'Annuler'),
      h('button', { class: 'btn danger', type: 'button', onclick: async () => { close(); await run(); } }, action)),
  ]);
}

let uid = 0;
export function field(label, input, hint) {
  input.id = input.id || `champ-${++uid}`;
  return h('div', { class: 'field' }, h('label', { htmlFor: input.id }, label), input, hint && h('p', { class: 'hint' }, hint));
}

export function toggle(label, checked, onchange, hint) {
  return h('label', { class: 'toggle' },
    h('input', { type: 'checkbox', checked, data: { focus: `case ${label}` }, onchange: e => onchange(e.target.checked, e.target) }),
    h('span', {}, label, hint && h('small', {}, hint)));
}
