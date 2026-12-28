// Même calcul que theme_css() dans modules/settings_manager.py.
const RADIUS = { droit: ['0px', '0px'], doux: ['5px', '9px'], rond: ['12px', '22px'] };

function luminance(hex) {
  const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map(c => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrast(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

const inkOn = color => contrast('#ffffff', color) > contrast('#000000', color) ? '#ffffff' : '#0b0f10';

export function themeVars(theme) {
  const [small, large] = RADIUS[theme.shape];
  const vars = Object.fromEntries(Object.entries(theme.colors).map(([k, v]) => [`--${k}`, v]));
  return {
    ...vars,
    '--on-accent': inkOn(theme.colors.accent),
    '--on-danger': inkOn(theme.colors.danger),
    '--font-title': `"${theme.font_title}", "Arial Narrow", sans-serif`,
    '--font-body': `"${theme.font_body}", system-ui, sans-serif`,
    '--radius': small,
    '--radius-lg': large,
    // Barres de défilement, cases et sélecteurs du navigateur : clairs ou sombres.
    '--scheme': luminance(theme.colors.bg) > 0.3 ? 'light' : 'dark',
  };
}

export function applyTheme(theme, target = document.documentElement) {
  loadFont(theme.font_title);
  loadFont(theme.font_body);
  Object.entries(themeVars(theme)).forEach(([k, v]) => target.style.setProperty(k, v));
  // Sans décor, pas d'attribut : la page garde son fond uni.
  if (theme.decor === 'aucun') delete target.dataset.decor;
  else target.dataset.decor = theme.decor;
}

// Une police absente de Google Fonts échoue sans bruit : si elle est installée
// sur le PC, le navigateur l'utilise quand même.
const loaded = new Set();
export function loadFont(name) {
  if (loaded.has(name) || !/^[A-Za-z0-9][A-Za-z0-9 -]{0,39}$/.test(name)) return;
  loaded.add(name);
  const link = document.createElement('link');
  link.rel = 'stylesheet';
  link.href = `https://fonts.googleapis.com/css?family=${name.replaceAll(' ', '+')}:400,500,600,700&display=swap`;
  document.head.append(link);
}
