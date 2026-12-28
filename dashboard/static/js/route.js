import { h } from './dom.js';

export const KIND = { story: 'Étape', boss: 'Boss', ending: 'Fin' };

// Le parcours : la ligne d'étapes qui représente un run partout dans
// l'application (page en direct, liste des jeux, overlay OBS).
//   steps   : types d'étapes, ou étapes complètes avec leur nom
//   onPick  : rend les étapes cliquables
export function route(steps, current, { onPick, small = false, label } = {}) {
  const total = steps.length;
  const list = h('ol', {
    class: `route${small ? ' small' : ''}${total > 30 ? ' dense' : ''}`,
    role: onPick ? null : 'img',
    'aria-label': label || `Étape ${Math.min(current + 1, total)} sur ${total}`,
  });
  steps.forEach((step, i) => {
    const kind = step.type || step;
    const name = step.name || '';
    const state = i < current ? 'done' : i === current ? 'here' : 'next';
    const mark = h('span', { class: 'mark' });
    list.append(h('li', { class: `${kind} ${state}` }, onPick
      ? h('button', {
        type: 'button', class: 'stop', title: name, onclick: () => onPick(i),
        'aria-label': `${KIND[kind]} ${i + 1} : ${name}`, 'aria-current': state === 'here' ? 'step' : null,
        data: { focus: `etape-${i}` },
      }, mark)
      : h('span', { class: 'stop' }, mark)));
  });
  return list;
}
