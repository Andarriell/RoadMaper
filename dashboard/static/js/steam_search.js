// Trouver un jeu sur Steam par son nom. Aucune clé n'est nécessaire.
import { field, h, openDialog } from './dom.js';
import { call } from './api.js';

export const steamGames = name => call(`/api/steam/search?q=${encodeURIComponent(name)}`);

// « dark souls 3 » doit trouver « DARK SOULS™ 3 », et « pokemon » « Pokémon ».
export const plain = text => text.normalize('NFD').replace(/[\u0300-\u036f™®©]/g, '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();

export const steamCover = appid => `https://cdn.cloudflare.steamstatic.com/steam/apps/${appid}/library_600x900.jpg`;

// Ouvre une recherche déjà remplie ; onPick reçoit { appid, name }.
export function pickSteamGame(name, onPick) {
  openDialog('Trouver le jeu sur Steam', close => {
    const results = h('div', { class: 'results', role: 'status' });
    const input = h('input', { type: 'text', value: name, autocomplete: 'off', oninput: () => { clearTimeout(timer); timer = setTimeout(search, 350); } });
    let timer = 0, last = 0;
    async function search() {
      const mine = ++last;
      let content;
      try {
        const games = input.value.trim().length < 2 ? [] : await steamGames(input.value.trim());
        content = games.map(g => h('button', { class: 'result', type: 'button', onclick: () => { close(); onPick(g); } },
          h('img', { class: 'cover', src: steamCover(g.appid), alt: '', loading: 'lazy', onerror: e => { e.target.style.visibility = 'hidden'; } }), h('span', {}, g.name)));
        if (!content.length) content = [h('p', { class: 'hint' }, 'Aucun jeu trouvé sur Steam.')];
      } catch (e) {
        content = [h('p', { class: 'error' }, e.message)];
      }
      if (mine === last) results.replaceChildren(...content); // une réponse en retard n'écrase pas la dernière
    }
    search();
    return h('form', { onsubmit: e => { e.preventDefault(); clearTimeout(timer); search(); } },
      field('Nom du jeu', input), results,
      h('div', { class: 'row end' }, h('button', { class: 'btn', type: 'button', onclick: close }, 'Annuler')));
  });
}
