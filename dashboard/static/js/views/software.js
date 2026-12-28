// Ce qui n'existe que dans le logiciel : la version et le dossier des données.
import { h, openDialog, region, toast } from '../dom.js';
import { attempt, call } from '../api.js';
import { checkVersion, store } from '../store.js';

export function software(zone) {
  const version = h('div', {});
  const drawVersion = () => region(version, null, () => {
    const { available, url, installable } = store.update || {};
    return [
      h('p', {}, `Tu as la version ${store.version}. `, available && `La version ${available} est sortie.`),
      h('div', { class: 'row' },
        available && updateButton(url, installable),
        available && h('a', { class: 'btn', href: url, target: '_blank', rel: 'noreferrer' }, 'Voir ce qui change'),
        h('button', { class: 'btn', type: 'button', onclick: async () => {
          const result = await attempt(() => checkVersion(true));
          if (result && !result.available) toast('Tu as la dernière version');
          drawVersion();
        } }, 'Chercher une mise à jour')),
    ];
  }, true);
  drawVersion();
  if (!store.update) checkVersion().then(drawVersion);
  region(zone, null, () => [
    h('h2', {}, 'Version'),
    version,
    h('h2', {}, 'Tes données'),
    h('p', {}, 'Tes fiches, tes réglages et ta connexion Twitch sont sur ce PC, à part du logiciel : une mise à jour ne les efface pas.'),
    h('p', { class: 'hint' }, 'Ce dossier donne accès à ton compte Twitch : ne le montre pas en stream et ne le partage pas.'),
    h('button', { class: 'btn', type: 'button', onclick: () => attempt(() => call('/api/desktop/folder', 'POST', {})) }, 'Ouvrir le dossier'),
  ], true);
}

// Une copie qui n'a pas été installée ne peut pas se remplacer elle-même : on
// donne alors la page de téléchargement.
export const updateButton = (url, installable) => installable
  ? h('button', { class: 'btn primary', type: 'button', onclick: updateDialog }, 'Mettre à jour')
  : h('a', { class: 'btn primary', href: url, target: '_blank', rel: 'noreferrer' }, 'Télécharger');

function updateDialog() {
  const zone = h('div', {});
  let step = '';
  const dialog = openDialog(`Installer RoadMaper ${store.update.available}`, close => {
    const cancel = h('button', { class: 'btn', type: 'button', onclick: close }, 'Annuler');
    const ask = error => zone.replaceChildren(
      ...(error ? [h('p', { class: 'error', role: 'alert' }, error)] : []),
      h('p', {}, 'Pendant l’installation, le bot quitte le chat et l’overlay s’arrête. RoadMaper se rouvre ensuite tout seul, avec tes fiches et tes réglages.'),
      h('div', { class: 'row end' }, cancel, h('button', { class: 'btn primary', type: 'button', onclick: run }, error ? 'Réessayer' : 'Installer')));

    async function run() {
      const bar = h('progress', { max: 100, value: 0, 'aria-label': 'Téléchargement' });
      const text = h('p', { role: 'status' }, 'Téléchargement…');
      zone.replaceChildren(text, bar, h('div', { class: 'row end' }, cancel));
      let state = await attempt(() => call('/api/desktop/update', 'POST', {}));
      while (state?.step && dialog.open) {
        ({ step } = state);
        bar.value = state.percent;
        if (step === 'installation') {
          text.textContent = 'RoadMaper se ferme, s’installe et se rouvre tout seul.';
          cancel.hidden = true;
        }
        await new Promise(resolve => setTimeout(resolve, 400));
        try { state = await call('/api/desktop/update'); } catch { return; } // le logiciel vient de se fermer
      }
      step = '';
      if (dialog.open) ask(state?.error || 'La mise à jour n’a pas pu commencer.');
    }
    ask();
    return zone;
  });
  // Échap ferme la boîte : c'est annuler, sauf quand l'installation est lancée.
  dialog.addEventListener('cancel', e => { if (step === 'installation') e.preventDefault(); });
  dialog.addEventListener('close', () => { if (step === 'telechargement') call('/api/desktop/update', 'POST', { cancel: true }).catch(() => {}); });
}
