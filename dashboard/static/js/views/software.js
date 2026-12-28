// Ce qui n'existe que dans le logiciel : le dossier des données et la reprise de
// la version navigateur.
import { confirmDialog, h, region, toast } from '../dom.js';
import { attempt, call } from '../api.js';

export function software(zone) {
  region(zone, null, () => [
    h('h2', {}, 'Tes données'),
    h('p', {}, 'Tes fiches, tes réglages et ta connexion Twitch sont sur ce PC, à part du logiciel : une mise à jour ne les efface pas.'),
    h('p', { class: 'hint' }, 'Ce dossier donne accès à ton compte Twitch : ne le montre pas en stream et ne le partage pas.'),
    h('button', { class: 'btn', type: 'button', onclick: () => attempt(() => call('/api/desktop/folder', 'POST', {})) }, 'Ouvrir le dossier'),
    h('h2', {}, 'Reprendre la version navigateur'),
    h('p', {}, 'Tu utilisais streamdash avec demarrer.bat ? Récupère tes fiches, tes comptes et tes réglages.'),
    h('p', { class: 'hint' }, 'Si OBS lit death_count.txt ou timer.txt, choisis ensuite ces fichiers dans le nouveau dossier. Le lien de l’overlay, lui, ne change pas.'),
    h('button', {
      class: 'btn', type: 'button',
      onclick: () => confirmDialog('Remplacer les données du logiciel ?', 'Celles de la version navigateur prennent leur place. Les actuelles sont gardées dans « sauvegardes », dans le dossier de tes données.', 'Choisir le dossier', importData),
    }, 'Choisir le dossier'),
  ], true);
}

export async function importData() {
  const result = await attempt(() => call('/api/desktop/import', 'POST', {}));
  if (result?.imported) toast('Données reprises, streamdash redémarre…');
}
