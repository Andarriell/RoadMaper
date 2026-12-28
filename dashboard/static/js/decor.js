// Décors animés, dessinés par la carte graphique derrière le dashboard. Ils
// doivent rester légers, un jeu tourne à côté : demi-définition, 30 images par
// seconde, rien quand la fenêtre est cachée ni sur un PC sans carte graphique.
// L'overlay OBS n'en a pas : il garde l'ambiance fixe de css/decor.css.
import { applyTheme } from './theme.js';
import { store } from './store.js';

const FRAME_MS = 32;
const MAX_PIXELS = 520000;
// L'horloge repart de zéro avant que les nombres perdent leur précision sur la
// carte graphique, ce qui figerait les décors après quelques heures de stream.
const START = 40, LOOP = 3600;

const VERTEX = 'attribute vec2 p; void main() { gl_Position = vec4(p, 0., 1.); }';

// hash : formule « Hash without Sine » de Dave Hoskins, sous licence MIT.
const COMMON = `
precision highp float;
uniform vec2 size; uniform float t; uniform vec3 bg, accent, danger;
float hash(vec2 p) { vec3 q = fract(p.xyx * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float noise(vec2 p) {
  vec2 i = floor(p), f = p - i; f = f*f*(3. - 2.*f);  // pas fract(p) : son arrondi trace parfois une ligne
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
float cloud(vec2 p) { float v = 0., a = .5; for (int i = 0; i < 4; i++) { v += a*noise(p); p = p*2.03 + 17.; a *= .5; } return v; }
mat2 spin(float a) { float c = cos(a), s = sin(a); return mat2(c, -s, s, c); }
vec4 over(vec4 under, vec3 color, float a) { return vec4(mix(under.rgb, color, a), max(under.a, a)); }
`;

// Chaque décor remplit la couleur « o » au point u : y va de 0 en bas à 1 en
// haut, x de 0 à w.
const DECORS = {
  grille: `
  const float horizon = .47;
  float side = u.x - w*.5;
  vec4 o = vec4(danger, .62*exp(-abs(y - horizon)*6.5));
  if (y > horizon) {
    // La faille : deux arcs électriques qui se tordent dans le ciel
    for (int i = 0; i < 2; i++) { float e = float(i);
      float arc = .79 + .13*e + (cloud(vec2(u.x*2.1 + e*9. - t*.22, t*.5 + e*4.)) - .47)*.42;
      float d = abs(y - arc), pulse = .55 + .45*noise(vec2(t*2.6, e*7. + u.x*.8));
      vec3 c = e < .5 ? accent : danger;
      o = over(o, c, pulse*.42*exp(-d*17.));
      o = over(o, mix(c, vec3(1.), .55), pulse*smoothstep(.0045, .0, d)); }
    vec2 p = u*22., id = floor(p); float s = hash(id);
    vec2 star = fract(p) - .5 - (vec2(hash(id + 5.), hash(id + 9.)) - .5)*.7;
    o = over(o, mix(accent, vec3(1.), .6), step(.8, s)*(.25 + .75*pow(.5 + .5*sin(t*(.8 + 2.*s) + s*70.), 2.))*smoothstep(.12, .0, length(star)));
  } else {
    // Le sol file vers nous ; les traits s'épaississent sans jamais passer sous un pixel
    float deep = .16/(horizon - y + .012);
    vec2 g = vec2(side*deep*4.2, deep*3. + t*.9), d = abs(fract(g) - .5);
    float across = max(.017, (4.2 + abs(g.x)/.16)*deep/size.y), along = max(.03, 19.*deep*deep/size.y);
    float wave = .5 + .5*pow(.5 + .5*sin(g.y*.45 + t*.8), 5.);
    float fade = smoothstep(6., 1., deep);
    o = over(o, danger, fade*min(1., .03/along)*wave*(smoothstep(along, .0, d.y) + .16*smoothstep(.26, .0, d.y)));
    o = over(o, accent, fade*min(1., .017/across)*(smoothstep(across, .0, d.x) + .15*smoothstep(.2, .0, d.x)));
  }`,

  lune: `
  vec2 m = u - vec2(w*.66, .85);
  float far = length(m), breath = .5 + .5*sin(t*.45);
  vec4 o = vec4(vec3(.84, .08, .2), (.42 + .1*breath)*exp(-max(0., far - .2)*2.6));
  // Mers et cratères de la lune
  float relief = cloud(m*9. + 40.)*.6 + cloud(m*22. + 7.)*.4;
  vec3 moon = mix(vec3(.5, .02, .1), vec3(1., .3, .29), smoothstep(.3, .66, relief));
  o = over(o, moon*(.82 + .3*smoothstep(.21, -.1, m.x + m.y)), smoothstep(.212, .206, far));
  // Nuages qui passent devant, brume qui rampe en bas
  float veil = cloud(vec2(u.x*1.5 - t*.045, y*4.6 + t*.012));
  o = over(o, bg*.55, .9*smoothstep(.46, .74, veil)*smoothstep(.32, .75, y));
  float mist = cloud(vec2(u.x*1.7 + t*.06, y*3.4 - t*.03));
  o = over(o, vec3(.62, .05, .2), .55*smoothstep(.36, .82, mist)*smoothstep(.85, .0, y));
  // Chauves-souris
  for (int i = 0; i < 7; i++) { float e = float(i), s = hash(vec2(e, 3.)), z = .028 + .034*hash(vec2(e, 9.));
    float x = fract(t*(.018 + .022*s) + s*7.)*(w + .3) - .15;
    vec2 b = (u - vec2(s > .5 ? w - x : x, .42 + .5*hash(vec2(e, 5.)) + .035*sin(t*(.9 + s) + e*2.)))/z;
    float a = abs(b.x), flap = sin(t*(9. + 4.*s) + e*3.);
    float top = .1 + (.42 + .5*flap)*a - .5*a*a*(.6 + .4*flap), under = top - .5*(1. - a) + .13*abs(sin(a*6.3));
    float wing = smoothstep(1.02, .94, a)*smoothstep(.06, .0, b.y - top)*smoothstep(-.06, .0, b.y - under);
    float body = smoothstep(.04, .0, length(b*vec2(1.9, .85) - vec2(0., -.02)) - .3);
    o = over(o, bg*.22, max(wing, body)); }`,

  flammes: `
  // Le bruit monte et se tord : ce sont les langues de feu
  vec2 q = vec2(u.x*5.2, y*2.3 - t*1.05);
  q.x += (cloud(vec2(u.x*2.6, y*3.2 - t*.7)) - .5)*1.9;
  float reach = .34 + .34*noise(vec2(u.x*1.9 + 3., t*.28)) + .14*noise(vec2(u.x*7., t*.9));
  float k = clamp(.74 - y/reach*.86 + (cloud(q) - .47)*3.1, 0., 1.);
  vec3 c = mix(vec3(.42, .03, .0), vec3(.93, .20, .01), smoothstep(.05, .5, k));
  c = mix(c, mix(vec3(1., .42, .03), accent, smoothstep(.6, 1., k)), smoothstep(.42, .85, k));
  c = mix(c, vec3(1., .93, .62), smoothstep(.93, 1., k)*.55*smoothstep(.34, .0, y));
  vec4 o = vec4(c, smoothstep(.02, .4, k));
  o = over(o, vec3(.85, .2, .02), .38*exp(-y*2.6)*(1. - o.a));
  // Braises qui s'envolent
  for (int i = 0; i < 3; i++) { float e = float(i);
    vec2 p = vec2(u.x*(9. + 4.*e) + sin(t*.7 + y*5. + e)*.5, y*(6. + 2.*e) - t*(1.1 + .5*e)), id = floor(p) + e*31.;
    float s = hash(id); vec2 d = fract(p) - .5 - (vec2(hash(id + 7.), hash(id + 13.)) - .5)*.7;
    o = over(o, mix(accent, vec3(1., .5, .15), s), step(.72, s)*smoothstep(.085, .0, length(d))*(1. - y*.85)*(.6 + .4*sin(t*9. + s*40.))); }`,

  abysses: `
  // Rayons du soleil qui ondulent avec la surface
  vec2 d = u - vec2(w*.6, 1.45); float a = atan(d.x, -d.y);
  float ray = noise(vec2(a*8. + t*.16, t*.13))*noise(vec2(a*19. - t*.22, 5. + t*.1));
  ray = smoothstep(.12, .62, ray)*smoothstep(-.15, 1.05, y);
  float glint = pow(1. - abs(2.*cloud(vec2(u.x*3. + t*.12, y*5. - t*.1)) - 1.), 7.)*smoothstep(.55, 1.05, y);
  vec4 o = vec4(accent, ray*.62 + glint*.4);
  // Bulles
  for (int i = 0; i < 3; i++) { float e = float(i);
    vec2 cell = vec2(5. + 3.*e, 3. + 1.6*e), p = vec2(u.x*cell.x, y*cell.y - t*(.22 + .12*e)), id = floor(p) + e*57.;
    float s = hash(id), r = .05 + .11*hash(id + 3.);
    vec2 b = fract(p) - .5 - vec2((hash(id + 7.) - .5)*.5 + sin(t*1.3 + s*30.)*.07, (hash(id + 11.) - .5)*.5);
    b.x *= cell.y/cell.x;
    float l = length(b), rim = smoothstep(r, r - .018, l) - .82*smoothstep(r - .02, r - .05, l);
    rim += smoothstep(r*.32, 0., length(b - vec2(-r, r)*.38))*.9;
    o = over(o, mix(accent, vec3(1.), .55), step(.64, s)*clamp(rim, 0., 1.)*.75); }`,

  foret: `
  vec4 o = vec4(0.);
  // Troncs sur trois plans, le plus proche est le plus sombre, et brume entre eux
  for (int i = 0; i < 3; i++) { float e = float(i);
    float x = u.x*(9. - 2.6*e) + e*13. + (noise(vec2(y*3., e*9.)) - .5)*.35, id = floor(x);
    float f = abs(fract(x) - .5 - (hash(vec2(id, e)) - .5)*.4), l = (.09 + .13*hash(vec2(id, e + 4.)))*(1.25 - .35*y);
    o = over(o, bg*(.62 - .24*e), step(.38, hash(vec2(id, e + 9.)))*smoothstep(l, l - .03, f)*.95);
    float mist = cloud(vec2(u.x*(1.3 + .5*e) - t*(.05 + .03*e), y*3.2 + e*7. + t*.02));
    o = over(o, mix(bg, vec3(.55, .95, .72), .55), smoothstep(.32, .85, mist)*(.62 - .12*e)*smoothstep(1.05, .05, y)); }
  // Lucioles
  for (int i = 0; i < 2; i++) { float e = float(i);
    vec2 p = u*(4. + 2.5*e), id = floor(p) + e*71.; float s = hash(id);
    vec2 d = fract(p) - .5 - .27*vec2(sin(t*(.35 + s*.5) + s*40.), cos(t*(.3 + s*.4) + s*25.));
    float glow = step(.42, s)*pow(.5 + .5*sin(t*(.8 + s) + s*60.), 2.), l = length(d);
    o = over(o, accent, glow*(smoothstep(.045, .0, l) + .34*smoothstep(.22, .0, l))); }`,

  or: `
  vec2 d = u - vec2(w*.5, 1.12); float l = length(d*vec2(.7, 1.)), a = atan(d.x, -d.y);
  float glory = noise(vec2(a*7. + t*.05, 1.))*.6 + noise(vec2(a*15. - t*.07, 8.))*.4;
  vec4 o = vec4(mix(accent, vec3(1., .55, .1), smoothstep(.0, 1.1, l)), exp(-l*1.9)*(.35 + .85*glory));
  // Poussière d'or qui retombe en scintillant
  for (int i = 0; i < 4; i++) { float e = float(i), cell = 7. + 4.*e;
    vec2 p = vec2(u.x*cell + sin(t*.25 + e*2. + y*2.)*.6, y*cell + t*(.32 + .13*e)), id = floor(p) + e*43.;
    float s = hash(id), m = length(fract(p) - .5 - (vec2(hash(id + 5.), hash(id + 9.)) - .5)*.75);
    float shine = .35 + .65*pow(.5 + .5*sin(t*(1.2 + 2.*s) + s*50.), 3.);
    o = over(o, mix(accent, vec3(1., .97, .8), shine*.6), step(.5, s)*shine*(smoothstep(.075, .0, m) + .25*smoothstep(.2, .0, m))); }`,

  petales: `
  float veil = cloud(vec2(u.x*1.1 - t*.03, y*1.6));
  vec4 o = vec4(mix(danger, accent, .6), .5*smoothstep(.35, .9, veil)*smoothstep(1.1, .0, y) + .22*smoothstep(.7, .0, y));
  for (int i = 0; i < 4; i++) { float e = float(i);
    vec2 p = u*(3.2 + 1.9*e); p.y += t*(.30 + .07*e); p.x += t*(.13 + .03*e) + sin(t*.5 + y*2.2 + e*1.7)*.35;
    vec2 id = floor(p) + e*37.; float s = hash(id);
    vec2 b = fract(p) - .5 - (vec2(hash(id + 3.), hash(id + 8.)) - .5)*.5;
    b = spin(s*6.28 + t*(.5 + s)*(s > .75 ? -1. : 1.))*b;
    b.x /= .42 + .5*abs(cos(t*(.7 + s*.8) + s*20.));  // le pétale se retourne en tombant
    float shape = length(vec2(b.x*1.35, b.y + .35*abs(b.x)));  // pointe d'un côté, échancrure de l'autre
    float full = smoothstep(.155, .135, shape)*smoothstep(.0, .03, length(b - vec2(0., .15)) - .035);
    vec3 c = mix(accent, vec3(1., .93, .97), .25 + .5*smoothstep(-.12, .12, b.y));
    o = over(o, mix(c, danger, .07*e), step(.5, s)*full*(.95 - .14*e)); }`,

  etoiles: `
  float gas = cloud(vec2(u.x*1.5 + 4., y*1.5 + t*.035)), gas2 = cloud(vec2(u.x*2.1 - 9., y*1.8 + t*.05));
  vec4 o = vec4(mix(vec3(.16, .2, .95), danger, smoothstep(.4, .75, gas2)), .75*smoothstep(.42, .85, gas));
  // Étoiles qui défilent de haut en bas, comme dans un jeu de tir d'arcade
  for (int i = 0; i < 4; i++) { float e = float(i), cell = 26. + 14.*e, col = floor(u.x*cell) + e*101., s = hash(vec2(col, e));
    float p = y*(1.1 + .3*e) + t*(.10 + .22*e)*(.7 + .6*s) + s*17., id = floor(p), k = hash(vec2(col, id));
    float x = fract(u.x*cell) - .5, trail = .012 + .017*e*(1. + s), q = fract(p) - .5 - (hash(vec2(id, col)) - .5)*.8;
    vec3 c = k > .93 ? accent : k > .87 ? danger : vec3(.86, .92, 1.);
    o = over(o, c, step(.62, k)*smoothstep(.30, .05, abs(x))*smoothstep(trail, 0., abs(q))*(.45 + .18*e)); }`,
};

const canvas = document.getElementById('decor');
// failIfMajorPerformanceCaveat : sans carte graphique, le processeur ferait le
// travail et ralentirait tout le PC. Mieux vaut alors le fond uni.
const gl = canvas.getContext('webgl', { alpha: true, antialias: false, powerPreference: 'low-power', failIfMajorPerformanceCaveat: true });
const reduced = matchMedia('(prefers-reduced-motion: reduce)');

let shown = '';
let colors = null;
let program = null;
let uniforms = {};
let clock = START;
let last = 0;
let frame = 0;

export const motionReduced = () => reduced.matches;

// Point de passage unique du dashboard : variables CSS, polices et décor.
export function showTheme(theme) {
  applyTheme(theme);
  colors = theme.colors;
  if (theme.decor !== shown) {
    shown = theme.decor;
    build();
  }
  play();
}

// À rappeler quand le réglage « animer le décor » change.
export function play() {
  cancelAnimationFrame(frame);
  if (!program) return;
  draw();
  if (store.settings.animations && !reduced.matches) frame = requestAnimationFrame(tick);
}

function tick(now) {
  frame = requestAnimationFrame(tick);
  if (now - last < FRAME_MS) return;
  // Au retour d'une fenêtre cachée, le décor reprend là où il en était.
  clock += Math.min(100, now - last) / 1000;
  if (clock > START + LOOP) clock = START;
  last = now;
  draw();
}

function draw() {
  const scale = Math.min(0.5, Math.sqrt(MAX_PIXELS / (innerWidth * innerHeight)));
  const width = Math.max(1, Math.round(innerWidth * scale)), height = Math.max(1, Math.round(innerHeight * scale));
  if (canvas.width !== width || canvas.height !== height) Object.assign(canvas, { width, height });
  gl.viewport(0, 0, width, height);
  gl.uniform2f(uniforms.size, width, height);
  gl.uniform1f(uniforms.t, clock);
  for (const name of ['bg', 'accent', 'danger']) {
    gl.uniform3fv(uniforms[name], [1, 3, 5].map(i => parseInt(colors[name].slice(i, i + 2), 16) / 255));
  }
  gl.drawArrays(gl.TRIANGLES, 0, 3);
}

function build() {
  if (program) gl.deleteProgram(program);
  program = gl && Object.hasOwn(DECORS, shown) && !gl.isContextLost() ? compile(DECORS[shown]) : null;
  canvas.hidden = !program;
  if (!program) return;
  gl.useProgram(program);
  uniforms = Object.fromEntries(['size', 't', 'bg', 'accent', 'danger'].map(name => [name, gl.getUniformLocation(program, name)]));
  // Un seul triangle, plus grand que l'écran : la carte graphique fait le reste.
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
}

// Un pilote qui refuse le décor ne doit pas empêcher le dashboard de s'ouvrir.
function compile(body) {
  const result = gl.createProgram();
  const main = `${COMMON}void main() { vec2 u = gl_FragCoord.xy/size.y; float w = size.x/size.y, y = u.y;${body}\n  gl_FragColor = vec4(o.rgb*o.a, o.a);\n}`;
  for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, main]]) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(result, shader);
    gl.deleteShader(shader);
  }
  gl.bindAttribLocation(result, 0, 'p');
  gl.linkProgram(result);
  if (gl.getProgramParameter(result, gl.LINK_STATUS)) return result;
  console.warn('Décor non affiché :', gl.getAttachedShaders(result).map(s => gl.getShaderInfoLog(s)).join('\n'));
  gl.deleteProgram(result);
  return null;
}

addEventListener('resize', () => { if (program) draw(); });
reduced.addEventListener('change', play);
// Un jeu qui plante peut redémarrer le pilote graphique : le décor revient seul.
canvas.addEventListener('webglcontextlost', event => { event.preventDefault(); cancelAnimationFrame(frame); program = null; });
canvas.addEventListener('webglcontextrestored', () => { build(); play(); });
