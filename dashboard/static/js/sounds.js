// Les sons des alertes. Ceux de RoadMaper sont fabriqués ici, sans aucun fichier ;
// leur liste est dans modules/alerts.py.

function note(ctx, out, { type = 'sine', f, to, at = 0, length = 0.3, gain = 0.3 }) {
  const o = ctx.createOscillator(), g = ctx.createGain(), t = ctx.currentTime + at;
  o.type = type;
  o.frequency.setValueAtTime(f, t);
  if (to) o.frequency.exponentialRampToValueAtTime(to, t + length);
  envelope(g, t, length, gain, 0.012);
  o.connect(g).connect(out);
  o.start(t);
  o.stop(t + length + 0.05);
}

function noise(ctx, out, { at = 0, length = 0.3, gain = 0.5, filter = 'lowpass', f = 800, to, q = 0.7, attack = 0.01 }) {
  const s = ctx.createBufferSource(), b = ctx.createBiquadFilter(), g = ctx.createGain(), t = ctx.currentTime + at;
  s.buffer = ctx.createBuffer(1, Math.ceil(ctx.sampleRate * length), ctx.sampleRate);
  const data = s.buffer.getChannelData(0);
  for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
  b.type = filter;
  b.Q.value = q;
  b.frequency.setValueAtTime(f, t);
  if (to) b.frequency.exponentialRampToValueAtTime(to, t + length);
  envelope(g, t, length, gain, attack);
  s.connect(b).connect(g).connect(out);
  s.start(t);
}

function envelope(g, t, length, gain, attack) {
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(gain, t + attack);
  g.gain.exponentialRampToValueAtTime(0.0001, t + length);
}

export const SOUNDS = {
  chute(c, o) {
    [392, 349, 311, 233].forEach((f, i) => note(c, o, { type: 'square', f, to: f * 0.94, at: i * 0.17, length: i === 3 ? 0.75 : 0.18, gain: 0.16 }));
    note(c, o, { f: 130, to: 38, at: 0.52, length: 0.7, gain: 0.7 });
  },
  glas(c, o) {
    for (const at of [0, 1.25]) [[1, 0.34, 2.4], [2, 0.2, 1.9], [2.4, 0.16, 1.6], [3, 0.1, 1.2], [4.5, 0.05, 0.8]].forEach(([m, gain, length]) => note(c, o, { f: 164.8 * m, at, length, gain }));
  },
  buzzer(c, o) {
    for (const [at, length] of [[0, 0.2], [0.27, 0.6]]) [155.6, 147].forEach(f => note(c, o, { type: 'sawtooth', f, at, length, gain: 0.24 }));
  },
  grondement(c, o) {
    const s = c.createBufferSource(), b = c.createBiquadFilter(), g = c.createGain(), t = c.currentTime;
    s.buffer = c.createBuffer(1, c.sampleRate * 1.8, c.sampleRate);
    const data = s.buffer.getChannelData(0);
    for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
    b.type = 'lowpass';
    b.frequency.setValueAtTime(140, t);
    b.frequency.linearRampToValueAtTime(900, t + 0.7);
    b.frequency.linearRampToValueAtTime(90, t + 1.8);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(0.7, t + 0.6);
    g.gain.linearRampToValueAtTime(0.0001, t + 1.8);
    s.connect(b).connect(g).connect(o);
    s.start();
    [73, 77.5, 110].forEach(f => note(c, o, { type: 'sawtooth', f, to: f * 0.72, length: 1.7, gain: 0.13 }));
  },
  tonnerre(c, o) {
    noise(c, o, { filter: 'bandpass', f: 2400, to: 300, length: 0.35, gain: 1.3 });
    [[0.12, 1.1, 1.8], [0.7, 1.2, 1.3], [1.35, 1.4, 0.9]].forEach(([at, length, gain]) => noise(c, o, { at, length, gain, f: 260, to: 70, attack: 0.12 }));
  },
  explosion(c, o) {
    noise(c, o, { f: 2600, to: 70, length: 1.5, gain: 1.3 });
    note(c, o, { f: 120, to: 30, length: 0.9, gain: 0.7 });
  },
  epee(c, o) {
    noise(c, o, { filter: 'bandpass', f: 1200, to: 6500, length: 0.2, gain: 0.9, attack: 0.09 });
    [[2217, 0.2, 1], [3322, 0.13, 0.8], [4699, 0.08, 0.6], [5920, 0.04, 0.4]].forEach(([f, gain, length]) => note(c, o, { type: 'triangle', f, at: 0.16, length, gain }));
  },
  fanfare(c, o) {
    [[523, 0, 0.13], [523, 0.14, 0.13], [523, 0.28, 0.13], [698, 0.42, 0.34], [659, 0.78, 0.15], [698, 0.94, 0.8], [880, 0.94, 0.8], [1047, 0.94, 0.8]]
      .forEach(([f, at, length]) => note(c, o, { type: 'square', f, at, length, gain: 0.12 }));
  },
  bravo(c, o) {
    // 150 claquements au hasard, plus rares au début et à la fin.
    for (let i = 0; i < 150; i++) {
      const at = Math.random() ** 0.85 * 2.1;
      const gain = 0.75 * (at < 0.25 ? at * 4 : 1) * (at > 1.5 ? Math.max(0.05, (2.15 - at) / 0.65) : 1) + 0.001;
      noise(c, o, { filter: 'bandpass', f: 900 + Math.random() * 1700, q: 1.4, at, length: 0.045, attack: 0.003, gain });
    }
  },
  piece(c, o) {
    note(c, o, { type: 'square', f: 988, length: 0.1, gain: 0.2 });
    note(c, o, { type: 'square', f: 1319, at: 0.085, length: 0.6, gain: 0.2 });
  },
  magie(c, o) {
    [1047, 1319, 1568, 2093, 1760, 2349, 2637, 3136].forEach((f, i) => {
      note(c, o, { type: 'triangle', f, at: i * 0.075, length: 0.55, gain: 0.2 });
      note(c, o, { f: f * 2.01, at: i * 0.075, length: 0.25, gain: 0.05 });
    });
  },
  bol(c, o) {
    [[196, 0.45, 3.4], [392.8, 0.26, 2.8], [589, 0.13, 2.1], [1061, 0.06, 1.3]].forEach(([f, gain, length]) => note(c, o, { f, length, gain }));
  },
};

// Ramène tous les sons à une force voisine, sans saturer à 100 %.
const LEVEL = { chute: 0.85, glas: 0.8, buzzer: 1.9, grondement: 1.6, tonnerre: 1.15, explosion: 0.65, epee: 1.6, fanfare: 1.7, bravo: 1.7, piece: 1.7, magie: 1.8, bol: 0.6 };
const FADE = 0.25;

// Joue un son fourni, ou le fichier du streamer trouvé à l'adresse « url ».
// Renvoie de quoi l'arrêter en fondu. Un moteur audio par son, fermé ensuite :
// la source OBS reste ouverte des heures sans rien faire tourner.
export function playSound(sound, volume, url) {
  const ctx = new AudioContext(), out = ctx.createGain();
  out.gain.value = volume / 100 * (LEVEL[sound] ?? 1);
  out.connect(ctx.destination);
  let file = null;
  if (Object.hasOwn(SOUNDS, sound)) SOUNDS[sound](ctx, out);
  else {
    file = new Audio(url);
    ctx.createMediaElementSource(file).connect(out);
    file.play().catch(() => {}); // fichier effacé ou illisible : l'image s'affiche quand même
  }
  let stopped = false;
  return () => {
    if (stopped) return;
    stopped = true;
    out.gain.setTargetAtTime(0, ctx.currentTime, FADE / 4);
    setTimeout(() => { file?.pause(); ctx.close(); }, FADE * 1000);
  };
}
