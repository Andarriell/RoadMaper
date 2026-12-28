import { h } from './dom.js';

// Mots remplacés par le bot dans un texte du streamer (voir _fill dans bot.py).
const TAGS = { '{pseudo}': 'Pseudo du viewer', '{jeu}': 'Jeu en cours', '{morts}': 'Nombre de morts' };

export function tagRow(input) {
  const insert = tag => {
    input.setRangeText(tag, input.selectionStart, input.selectionEnd, 'end');
    input.dispatchEvent(new Event('input'));
    input.focus();
  };
  return h('div', { class: 'row tags' }, h('span', { class: 'hint' }, 'Ajouter :'),
    Object.entries(TAGS).map(([tag, label]) => h('button', { class: 'btn small', type: 'button', onclick: () => insert(tag) }, label)));
}

// Pour les aperçus, quand personne n'a encore tapé la commande.
export const withExample = text => text.replace(/\{(pseudo|jeu|morts)\}/g, (_, tag) => ({ pseudo: 'un_viewer', jeu: 'Ton jeu', morts: 7 })[tag]);
