import { confirmDialog, field, h, region, toast, toggle } from '../dom.js';
import { attempt, call } from '../api.js';
import { catalog, saveSettings, store } from '../store.js';

const SIZE = { bandeau: [1920, 220], colonne: [440, 760] };
const ALERT_SIZE = [900, 700];
let zone = null;
let shown;

export function enter(main) {
  zone = h('div', {});
  main.append(h('div', { class: 'page-head' }, h('h1', {}, 'Overlay OBS')), zone);
  render();
}

export function leave() { zone = null; shown = undefined; }

// L'aperçu se met à jour seul ; la page n'est redessinée que si le run en
// direct change.
export function draw() {
  const current = store.state?.live.current;
  if (!zone || current === shown) return;
  shown = current;
  render();
}

const url = (page = 'overlay') => `${location.origin}/${page}?key=${store.overlayKey}`;

function render() {
  const o = store.settings.overlay;
  const save = async patch => { await saveSettings({ overlay: patch }, 'Overlay mis à jour'); if ('layout' in patch) render(); };
  const [width, height] = SIZE[o.layout];
  region(zone, null, () => h('div', { class: 'overlay-page' },
    h('div', { class: `screen ${o.layout}`, style: { '--w': width, '--h': height } },
      h('iframe', { src: `${url()}&demo=1`, title: "Aperçu de l'overlay", tabIndex: -1 })),
    store.state && !store.state.live.current && h('p', { class: 'screen-note' }, "C'est un exemple : aucun run n'est en direct. ",
      h('a', { href: '#jeux' }, 'Choisir un run')),
    h('div', { class: 'below even' },
      h('section', {}, h('h2', {}, 'Le mettre dans OBS'),
        obsGuide()),
      h('section', {}, h('h2', {}, "Ce qu'il montre"),
        field('Disposition', h('select', { onchange: e => save({ layout: e.target.value }) },
          Object.entries(catalog.overlay_layouts).map(([k, label]) => h('option', { value: k, selected: o.layout === k }, label)))),
        h('div', { class: 'grid2 tight' }, Object.entries(catalog.overlay_parts).map(([k, label]) => toggle(label, o.parts[k], v => save({ parts: { [k]: v } })))),
        range('Taille', 'scale', 50, 250, ' %', o, save),
        range('Opacité du fond', 'opacity', 0, 100, ' %', o, save),
        h('p', { class: 'hint' }, 'Un élément ne s’affiche que si le run en direct l’utilise. Couleurs et polices viennent de ',
          h('a', { href: '#parametres/apparence' }, 'Paramètres'), '.'))),
    h('div', { class: 'below even' },
      h('section', {}, h('h2', {}, 'Les alertes : image et son'),
        h('p', {}, 'Une deuxième source montre l’image et joue le son d’une commande. Choisis-les dans la page ', h('a', { href: '#commandes' }, 'Commandes'), '.'),
        alertsGuide()),
      h('section', {}, h('h2', {}, 'Régler le son des alertes'),
        h('p', {}, 'Au départ, il passe par l’audio du bureau, comme celui de ton jeu.'),
        h('p', {}, 'Pour le régler à part, ou si tes viewers ne l’entendent pas, ouvre les propriétés de la source et coche « Contrôler l’audio via OBS ». Elle apparaît alors dans le mélangeur audio.'),
        h('p', {}, 'Toi, tu ne l’entends plus : pour l’avoir aussi dans ton casque, active le « Monitoring audio » de cette source, dans les propriétés audio avancées d’OBS.'),
        h('h2', {}, 'Si tes liens ont été vus en stream'),
        h('p', {}, "Ils ne permettent que de lire l'overlay et les alertes, mais tu peux les remplacer."),
        h('button', { class: 'btn', type: 'button', onclick: renew }, 'Créer de nouveaux liens')))), true);
}

// Aussi dans l'assistant de départ.
export function obsGuide() {
  const [width, height] = SIZE[store.settings.overlay.layout];
  return h('ol', { class: 'howto' },
    h('li', {}, 'Dans OBS, clique sur + dans « Sources », puis choisis « Navigateur ».'),
    h('li', {}, 'Colle ce lien dans « URL » :', linkRow(url(), "Lien de l'overlay")),
    h('li', {}, `Mets ${width} en largeur et ${height} en hauteur, puis valide.`),
    h('li', {}, 'Sans run en direct, l’overlay est invisible. Affiche un exemple pour le placer :', h('div', { class: 'row' },
      h('button', { class: 'btn', type: 'button', onclick: showDemo }, 'Montrer un exemple dans OBS'))));
}

function alertsGuide() {
  const [width, height] = ALERT_SIZE;
  return h('ol', { class: 'howto' },
    h('li', {}, 'Ajoute une autre source « Navigateur », et nomme-la Alertes.'),
    h('li', {}, 'Colle ce lien dans « URL » :', linkRow(url('alertes'), 'Lien des alertes')),
    h('li', {}, `Mets ${width} en largeur et ${height} en hauteur, puis valide.`),
    h('li', {}, 'La source est invisible entre deux alertes. Affiche un exemple pour la placer et régler le son :', h('div', { class: 'row' },
      h('button', { class: 'btn', type: 'button', onclick: showAlertDemo }, 'Montrer une alerte dans OBS'))));
}

function linkRow(value, label) {
  const link = h('input', { type: 'password', readOnly: true, value, 'aria-label': label, onfocus: e => e.target.select() });
  return h('div', { class: 'row' }, link, h('button', { class: 'btn primary', type: 'button', onclick: () => copy(value) }, 'Copier le lien'));
}

async function showAlertDemo() {
  const result = await attempt(() => call('/api/alerts/demo', 'POST', {}));
  if (result) toast(`Alerte affichée dans OBS pendant ${result.seconds} secondes`);
}

async function showDemo() {
  if (store.state?.live.current) { toast('Ton run est en direct : l’overlay le montre déjà.'); return; }
  const result = await attempt(() => call('/api/overlay/demo', 'POST', { on: true }));
  if (result) toast(`Exemple affiché dans OBS pendant ${Math.round(result.seconds / 60)} minutes`);
}

function range(label, key, min, max, unit, o, save) {
  const output = h('output', {}, o[key] + unit);
  const id = `overlay-${key}`;
  return h('div', { class: 'field' },
    h('div', { class: 'field-top' }, h('label', { htmlFor: id }, label), output),
    h('input', {
      type: 'range', id, min, max, step: 5, value: o[key],
      oninput: e => { output.textContent = e.target.value + unit; },
      onchange: e => save({ [key]: Number(e.target.value) }),
    }));
}

async function copy(value) {
  try {
    await navigator.clipboard.writeText(value);
    toast('Lien copié');
  } catch {
    toast('Copie impossible : sélectionne le lien et fais Ctrl+C.', 'error');
  }
}

function renew() {
  confirmDialog('Créer de nouveaux liens ?', 'Les anciens cesseront de marcher : il faudra coller les nouveaux dans tes deux sources OBS.', 'Créer de nouveaux liens', async () => {
    const result = await attempt(() => call('/api/overlay/key', 'POST', {}), 'Nouveaux liens créés');
    if (result) { store.overlayKey = result.key; render(); }
  });
}
