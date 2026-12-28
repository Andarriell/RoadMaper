import { h } from './dom.js';

// Le mouvement de chaque dessin fourni ; une image du streamer reste immobile.
const MOVES = {
  crane: 'shake', bombe: 'shake', eclair: 'shake', brise: 'shake', flamme: 'burn', trophee: 'jump', couronne: 'jump',
  etoile: 'jump', piece: 'spin', de: 'roll', calme: 'float', fantome: 'float', potion: 'float', coeur: 'beat',
  epee: 'slash', tombe: 'drop',
};

export const isFile = name => name.includes('.');

// Un GIF déjà chargé reprendrait en cours de route : une adresse neuve le relance.
export const mediaUrl = (name, key = '') => `/media/${name}?key=${encodeURIComponent(key)}&t=${Date.now()}`;
export const imageUrl = (name, key) => (isFile(name) ? mediaUrl(name, key) : `/static/alertes/${name}.svg`);

// Dessine une alerte dans « zone ». L'image est chargée avant d'apparaître, pour
// ne pas surgir après le texte ; si elle manque, le reste s'affiche sans elle.
export async function drawAlert(zone, { image, text, size }, key) {
  const picture = image && h('img', { src: imageUrl(image, key), alt: '', class: isFile(image) ? 'photo' : MOVES[image] });
  const ready = !picture || await picture.decode().then(() => true, () => false);
  zone.style.setProperty('--size', size / 100);
  zone.replaceChildren(...[ready && picture, text && h('p', {}, text)].filter(Boolean));
}
