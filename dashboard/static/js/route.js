import { h } from './dom.js';

export const KIND = { story: 'Étape', boss: 'Boss', ending: 'Fin' };

// Le parcours : la ligne d'étapes qui représente un run partout dans
// l'application (page en direct, liste des jeux, overlay OBS).
//   steps   : types d'étapes, ou étapes complètes avec leur nom
//   onPick  : rend les étapes cliquables
//   label   : texte pour les lecteurs d'écran ; vide si le dessin ne dit rien
export function route(steps, current, { onPick, small = false, label } = {}) {
  const total = steps.length;
  // Sans clic possible, c'est un dessin : une seule image pour un lecteur d'écran,
  // ou rien du tout s'il ne fait que décorer.
  const [listTag, itemTag] = onPick ? ['ol', 'li'] : ['div', 'span'];
  const list = h(listTag, {
    class: `route${small ? ' small' : ''}${total > 30 ? ' dense' : ''}`,
    ...(label === '' ? { 'aria-hidden': 'true' } : { role: onPick ? null : 'img', 'aria-label': label || `Étape ${Math.min(current + 1, total)} sur ${total}` }),
  });
  steps.forEach((step, i) => {
    const kind = step.type || step;
    const name = step.name || '';
    const state = i < current ? 'done' : i === current ? 'here' : 'next';
    const mark = h('span', { class: 'mark' });
    list.append(h(itemTag, { class: `${kind} ${state}` }, onPick
      ? h('button', {
        type: 'button', class: 'stop', title: name, onclick: () => onPick(i),
        'aria-label': `${KIND[kind]} ${i + 1} : ${name}`, 'aria-current': state === 'here' ? 'step' : null,
        data: { focus: `etape-${i}` },
      }, mark)
      : h('span', { class: 'stop' }, mark)));
  });
  return list;
}
