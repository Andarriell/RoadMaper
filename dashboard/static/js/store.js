import { call, attempt } from './api.js';
import { syncClock } from './time.js';

const boot = JSON.parse(document.getElementById('boot').textContent);

export const catalog = boot.catalog;
export const store = { settings: boot.settings, overlayKey: boot.overlay_key, media: boot.media, desktop: boot.desktop, version: boot.version, update: null, updateLater: false, state: null, viewed: null, online: true };

// Le mot à taper dans le chat : le streamer peut le changer dans Paramètres.
export const command = key => `!${store.settings.chat.commands[key].names[0]}`;

const listeners = new Set();
export function onChange(listener) { listeners.add(listener); }
export function notify() { listeners.forEach(l => l()); }

export async function refresh() {
  const query = store.viewed ? `?run=${encodeURIComponent(store.viewed)}` : '';
  try {
    const state = await call(`/api/state${query}`);
    syncClock(state.now);
    store.state = state;
    store.online = true;
  } catch {
    store.online = false;
  }
  notify();
}

// Logiciel seulement. Au démarrage, une recherche ratée ne dérange personne :
// l'erreur ne remonte que si le streamer l'a demandée.
export async function checkVersion(force = false) {
  try {
    store.update = await call('/api/desktop/version', 'POST', { force });
    notify();
  } catch (e) {
    if (force) throw e;
  }
  return store.update;
}

// Action sur le run affiché : le serveur renvoie le run à jour, on l'affiche
// sans attendre la prochaine synchronisation.
export async function runAction(path, payload, success) {
  const run = store.state?.run;
  if (!run) return null;
  const result = await attempt(() => call(`/api/game/${run.file}/${path}`, 'POST', payload), success);
  if (result?.now) syncClock(result.now);
  if (result?.run && store.state.run?.file === result.run.file) store.state.run = result.run;
  notify();
  return result;
}

export const update = (field, value, success) => runAction('update', { field, value }, success);

export async function saveSettings(patch, success = 'Réglages enregistrés') {
  const settings = await attempt(() => call('/api/settings', 'POST', patch), success);
  if (settings) {
    store.settings = settings;
    notify();
  }
  return settings;
}
