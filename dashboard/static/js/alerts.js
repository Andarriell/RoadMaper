import { drawAlert, isFile, mediaUrl } from './alert.js';
import { playSound } from './sounds.js';
import { applyTheme } from './theme.js';

// Source OBS « Alertes » : une alerte à la fois, les suivantes attendent leur tour.
const WAITING = 5; // au-delà, des viewers pourraient remplir l'écran pour des minutes
const EVERY = 500;
const LEAVE = 240; // durée de l'animation de sortie, voir alert.css

const zone = document.getElementById('alerte');
const key = new URLSearchParams(location.search).get('key') || '';
const queue = [];
let last = null;
let current = null;

async function poll() {
  try {
    const response = await fetch(`/api/alerts?key=${encodeURIComponent(key)}${last === null ? '' : `&after=${last}`}`);
    if (response.ok) {
      const data = await response.json();
      last = data.last;
      if (data.theme) applyTheme(data.theme);
      data.alerts.forEach(add);
    }
  } catch { /* RoadMaper est fermé ou redémarre : on réessaie */ }
  setTimeout(poll, EVERY);
}

function add(alert) {
  if (queue.length < WAITING) queue.push(alert);
  // L'exemple qui sert à placer la source laisse passer tout de suite une vraie alerte.
  if (current?.demo) finish(current);
  else if (!current) next();
}

async function next() {
  const alert = queue.shift();
  if (!alert) return;
  current = alert;
  await drawAlert(zone, alert, key);
  if (alert.done) return; // l'exemple a été interrompu pendant que son image chargeait
  zone.className = 'alert';
  zone.hidden = false;
  alert.timer = setTimeout(() => finish(alert), alert.seconds * 1000);
  if (alert.sound) alert.stop = playSound(alert.sound, alert.volume, isFile(alert.sound) ? mediaUrl(alert.sound, key) : '');
}

function finish(alert) {
  if (alert.done) return;
  alert.done = true;
  clearTimeout(alert.timer);
  alert.stop?.();
  zone.classList.add('leaving');
  setTimeout(() => {
    zone.hidden = true;
    current = null;
    next();
  }, LEAVE);
}

poll();
