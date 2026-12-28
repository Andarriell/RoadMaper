import { confirmDialog, field, h, openDialog, toast } from '../dom.js';
import { attempt, call } from '../api.js';
import { drawAlert, imageUrl, isFile, mediaUrl } from '../alert.js';
import { playSound } from '../sounds.js';
import { catalog, store } from '../store.js';
import { tagRow, withExample } from '../tags.js';

const { images, sounds, limits, max_text: maxText, max_file: maxFile } = catalog.alerts;
const MAX_SIZE = `${maxFile / 1024 / 1024} Mo au plus`;
const EMPTY = { image: '', sound: '', text: '', seconds: 5, volume: 70, size: 100 };

// Un point de départ pour les commandes où l'image et le son vont de soi.
function suggestion(key) {
  const { norage, nightmare } = store.settings.chat;
  const known = {
    death: { image: 'crane', sound: 'chute', text: 'Mort n° {morts}', seconds: 4 },
    nightmare: { image: 'flamme', sound: 'grondement', text: `{pseudo} réclame le mode ${nightmare.label}`.slice(0, maxText) },
    norage: { image: 'calme', sound: 'bol', text: `{pseudo} ajoute ${norage.minutes} minutes` },
    split: { image: 'eclair', sound: 'epee', text: 'Étape validée' },
    essai: { image: 'de', sound: 'piece', text: 'Nouvel essai' },
    finishrun: { image: 'trophee', sound: 'fanfare', text: 'Run terminé !', seconds: 8 },
  };
  return { ...EMPTY, ...(known[key] || { image: 'etoile', sound: 'magie' }) };
}

// Ce que montre une commande, en un bouton : sa vignette, ou l'invitation à en choisir une.
export function alertButton(alert, name, onclick, focus) {
  return h('button', { class: `btn small alert-button ${alert ? 'set' : ''}`, type: 'button', data: { focus }, onclick, 'aria-label': `${alert ? 'Modifier' : 'Ajouter'} l’image et le son de ${name}` },
    alert?.image && h('img', { src: imageUrl(alert.image), alt: '', onerror: e => e.target.remove() }), alert ? 'Modifier' : 'Ajouter');
}

// save(alert) renvoie faux si l'enregistrement est refusé ; null retire l'alerte.
export function editAlert(name, alert, save, key) {
  const a = alert ? { ...alert } : suggestion(key);
  let stop = null;
  const silence = () => { stop?.(); stop = null; };
  const listen = () => {
    silence();
    if (a.sound) stop = playSound(a.sound, a.volume, isFile(a.sound) ? mediaUrl(a.sound) : '');
  };

  const stage = h('div', { class: 'alert', 'aria-hidden': true });
  const show = () => drawAlert(stage, { ...a, text: withExample(a.text) });
  const image = picker('image', 'Aucune image', images, show);
  const sound = picker('sound', 'Aucun son', sounds, listen);
  const text = h('input', { type: 'text', maxLength: maxText, value: a.text, oninput: e => { a.text = e.target.value; show(); } });

  const dialog = openDialog(`Image et son de ${name}`, close => h('form', {
    onsubmit: async e => { e.preventDefault(); if (await save({ ...a })) close(); },
  },
  h('div', { class: 'two' },
    h('div', {},
      h('div', { class: 'stage' }, stage),
      h('div', { class: 'row stage-actions' },
        h('button', { class: 'btn', type: 'button', onclick: () => { show(); listen(); } }, 'Essayer'),
        h('span', { class: 'hint' }, 'Le pseudo et les nombres sont des exemples.')),
      slider('Durée', 'seconds', 1, ' s', 'Le son s’arrête en même temps que l’image.'),
      slider('Taille de l’image', 'size', 10, ' %', null, show)),
    h('div', {}, image.field, sound.field, slider('Volume', 'volume', 5, ' %'), field('Texte affiché', text, 'Laisse vide pour ne rien écrire.'), tagRow(text))),
  h('div', { class: 'row end' },
    alert && h('button', { class: 'btn quiet start', type: 'button', onclick: async () => { if (await save(null)) close(); } }, 'Tout enlever'),
    h('button', { class: 'btn', type: 'button', onclick: close }, 'Annuler'),
    h('button', { class: 'btn primary', type: 'submit' }, 'Enregistrer'))));
  dialog.classList.add('wide');
  dialog.addEventListener('close', silence);
  show();
  return dialog;

  function slider(label, prop, step, unit, hint, changed) {
    const id = `alerte-${prop}`, output = h('output', { htmlFor: id }, a[prop] + unit), [min, max] = limits[prop];
    return h('div', { class: 'field' }, h('div', { class: 'field-top' }, h('label', { htmlFor: id }, label), output),
      h('input', { type: 'range', id, min, max, step, value: a[prop], oninput: e => { a[prop] = Number(e.target.value); output.textContent = a[prop] + unit; changed?.(); } }),
      hint && h('p', { class: 'hint' }, hint));
  }

  // Liste des images (ou des sons) fournis et de ceux du streamer, avec de quoi en ajouter.
  function picker(prop, none, provided, changed) {
    const isImage = prop === 'image', kind = isImage ? 'image' : 'son';
    const select = h('select', { id: `alerte-${prop}`, onchange: e => choose(e.target.value) });
    const remove = h('button', { class: 'link', type: 'button', onclick: removeFile }, 'Supprimer ce fichier');
    const thumb = isImage && h('img', { class: 'thumb', alt: '' });
    const input = h('input', {
      type: 'file', class: 'visually-hidden', accept: isImage ? 'image/png,image/jpeg,image/gif,image/webp' : 'audio/mpeg,audio/ogg,audio/wav',
      onchange: async e => { const file = e.target.files[0]; e.target.value = ''; if (file) await upload(file); },
    });
    const files = () => store.media[isImage ? 'images' : 'sounds'];

    function fill() {
      const mine = files();
      // Effacé du dossier à la main : le dire, au lieu d'afficher un autre choix.
      const missing = isFile(a[prop]) && !mine.includes(a[prop]);
      select.replaceChildren(h('option', { value: '' }, none), missing && h('option', { value: a[prop] }, `${a[prop]} (introuvable)`) || '',
        mine.length ? h('optgroup', { label: isImage ? 'Tes images' : 'Tes sons' }, mine.map(n => h('option', { value: n }, n))) : '',
        h('optgroup', { label: 'Avec RoadMaper' }, Object.entries(provided).map(([k, label]) => h('option', { value: k }, label))));
      select.value = a[prop];
      remove.hidden = !mine.includes(a[prop]);
      if (thumb) { thumb.hidden = !a.image || missing; if (!thumb.hidden) thumb.src = imageUrl(a.image); }
    }
    function choose(value) { a[prop] = value; fill(); changed(); }
    async function upload(file) {
      // Le serveur le refuserait aussi, mais seulement après l'avoir reçu.
      if (file.size > maxFile) { toast(`Fichier trop lourd : ${MAX_SIZE}.`, 'error'); return; }
      const data = new FormData();
      data.append('file', file);
      const result = await attempt(() => call(`/api/media/${kind}`, 'POST', data), isImage ? 'Image ajoutée' : 'Son ajouté');
      if (result) { store.media = result.media; choose(result.name); }
    }
    function removeFile() {
      const file = a[prop];
      confirmDialog(`Supprimer ${file} ?`, `Les commandes qui l’utilisent ne ${isImage ? 'la montreront' : 'le joueront'} plus.`, 'Supprimer', async () => {
        silence();
        const result = await attempt(() => call(`/api/media/${file}`, 'DELETE'), 'Fichier supprimé');
        if (result) { store.media = result.media; store.settings = result.settings; choose(''); }
      });
    }

    fill();
    return {
      field: h('div', { class: 'field' }, h('label', { htmlFor: select.id }, isImage ? 'Image' : 'Son'),
        h('div', { class: 'row pick' }, thumb, select, h('label', { class: 'btn' }, isImage ? 'Mon image' : 'Mon son', input)),
        h('p', { class: 'hint' }, isImage ? `PNG, JPG, WebP ou GIF animé, ${MAX_SIZE}. ` : `MP3, OGG ou WAV, ${MAX_SIZE}. `, remove)),
    };
  }
}
