// Connexion des comptes Twitch et Steam, commune aux Paramètres et à
// l'assistant de premier lancement.
import { confirmDialog, field, h, region } from '../dom.js';
import { attempt, call } from '../api.js';
import { refresh } from '../store.js';

let accounts = null;
let polling = 0;

export async function loadAccounts() {
  accounts = await attempt(() => call('/api/accounts'));
  return accounts;
}

export function stopPolling() { clearTimeout(polling); }

export function twitchPanel(zone, onConnected, reconnect = false) {
  const redraw = async () => { await loadAccounts(); if (zone.isConnected) twitchPanel(zone, onConnected); refresh(); };
  region(zone, null, () => {
    const t = accounts?.twitch;
    if (!t) return null;
    if (t.connected && !reconnect) {
      const channel = h('input', { type: 'text', value: t.channel, placeholder: 'nom_de_ta_chaine', maxLength: 26 });
      return [
        t.expired ? h('p', { class: 'warn' }, 'La connexion à Twitch ne marche plus. Reconnecte-toi pour que le bot revienne dans le chat.')
          : h('p', {}, t.renewable ? ['Le bot parle avec le compte ', h('strong', {}, t.login), '. La connexion se renouvelle toute seule.']
          : 'Le bot utilise le jeton écrit dans le fichier .env. Il finira par expirer : reconnecte-toi ici pour ne plus avoir à t’en occuper.'),
        h('form', { onsubmit: async e => { e.preventDefault(); if (await attempt(() => call('/api/twitch/channel', 'POST', { channel: channel.value }), 'Chaîne enregistrée')) redraw(); } },
          field('Chaîne à suivre', h('div', { class: 'row' }, channel, h('button', { class: 'btn', type: 'submit' }, 'Enregistrer')), 'Celle où le bot lit et répond. Il change de chat tout seul.')),
        h('div', { class: 'row' },
          (t.expired || !t.renewable) && h('button', { class: 'btn primary', type: 'button', onclick: () => twitchPanel(zone, onConnected, true) }, 'Me reconnecter'),
          h('button', {
            class: 'btn', type: 'button',
            onclick: () => confirmDialog('Déconnecter le compte Twitch ?', 'Le bot ne pourra plus lire ni répondre dans le chat. Il faudra te reconnecter pour le relancer.', 'Déconnecter',
              async () => { if (await attempt(() => call('/api/twitch/disconnect', 'POST', {}), 'Compte déconnecté')) redraw(); }),
          }, 'Déconnecter ce compte')),
      ];
    }
    const appId = h('input', { type: 'text', autocomplete: 'off', placeholder: 'Suite de 30 lettres et chiffres', required: !t.has_default_app });
    return h('form', { onsubmit: e => { e.preventDefault(); connect(zone, appId.value.trim(), async login => { await redraw(); onConnected?.(login); }); } },
      !t.has_default_app && [
        h('p', {}, 'Twitch demande de déclarer une application, une seule fois et gratuitement :'),
        h('ol', { class: 'howto' },
          h('li', {}, 'Ouvre ', h('a', { href: 'https://dev.twitch.tv/console/apps/create', target: '_blank', rel: 'noopener' }, 'la page des applications Twitch'), ' (la double authentification doit être activée sur ton compte).'),
          h('li', {}, 'Nom : celui que tu veux. URL de redirection : ', h('code', {}, 'http://localhost'), '. Catégorie : Chat Bot. Type de client : ', h('strong', {}, 'Public'), '.'),
          h('li', {}, "Valide, ouvre l'application, puis copie son identifiant client ici.")),
        field('Identifiant client', appId)],
      h('p', { class: 'hint' }, 'Connecte-toi avec le compte qui parlera dans le chat : le tien, ou un compte créé pour le bot.'),
      h('div', { class: 'row' }, h('button', { class: 'btn primary', type: 'submit' }, 'Se connecter avec Twitch'),
        reconnect && h('button', { class: 'btn quiet', type: 'button', onclick: () => twitchPanel(zone, onConnected) }, 'Annuler')));
  }, true);
}

async function connect(zone, clientId, done) {
  const info = await attempt(() => call('/api/twitch/connect', 'POST', { client_id: clientId }));
  if (!info) return;
  const expires = Date.now() + info.expires_in * 1000;
  const url = new URL(info.verification_uri);
  const safe = url.protocol === 'https:' && url.hostname.endsWith('twitch.tv') ? info.verification_uri : 'https://www.twitch.tv/activate';
  window.open(safe, '_blank', 'noopener');
  region(zone, null, () => [
    h('p', {}, "Twitch s'ouvre dans ton navigateur. Vérifie qu'il affiche bien ce code, puis accepte :"),
    h('p', { class: 'device-code' }, info.user_code),
    h('div', { class: 'row' }, h('a', { class: 'btn', href: safe, target: '_blank', rel: 'noopener' }, "Rouvrir la page si elle n'apparaît pas"),
      h('button', { class: 'btn quiet', type: 'button', onclick: () => { stopPolling(); loadAccounts().then(() => twitchPanel(zone)); } }, 'Annuler')),
    h('p', { class: 'hint' }, 'Cette page continue toute seule dès que tu as validé.'),
  ], true);
  const poll = async () => {
    if (!zone.isConnected) return;
    const result = await attempt(() => call('/api/twitch/poll', 'POST', {}));
    if (result?.login) { done(result.login); return; }
    if (!result || Date.now() > expires) { await loadAccounts(); twitchPanel(zone); return; }
    polling = setTimeout(poll, info.interval * 1000);
  };
  polling = setTimeout(poll, info.interval * 1000);
}

export function steamPanel(zone) {
  region(zone, null, () => {
    const s = accounts?.steam;
    if (!s) return null;
    const key = h('input', { type: 'password', autocomplete: 'off', required: true, placeholder: s.connected ? 'Déjà enregistrée, colle-en une autre pour la changer' : '32 caractères' });
    const id = h('input', { type: 'text', inputMode: 'numeric', required: true, value: s.steam_id, placeholder: '7656…' });
    return h('form', {
      onsubmit: async e => {
        e.preventDefault();
        const result = await attempt(() => call('/api/steam/account', 'POST', { api_key: key.value, steam_id: id.value }));
        if (result) { await loadAccounts(); steamPanel(zone); zone.prepend(h('p', { class: 'good' }, `Connecté : ${result.games} jeux trouvés.`)); }
      },
    },
    h('p', {}, 'Facultatif : la liste des succès d’un jeu s’affiche sans compte. Avec ta clé, tu choisis aussi tes jeux dans ta bibliothèque, et les succès déjà débloqués se cochent tout seuls.'),
    field('Clé Steam', key, ['À créer sur ', h('a', { href: 'https://steamcommunity.com/dev/apikey', target: '_blank', rel: 'noopener' }, 'steamcommunity.com/dev/apikey'), ', avec localhost comme nom de domaine.']),
    field('Identifiant Steam', id, 'Dans Steam : ton pseudo en haut à droite, puis « Détails du compte ». Les détails des jeux de ton profil doivent être publics.'),
    h('button', { class: 'btn primary', type: 'submit' }, s.connected ? 'Changer de compte Steam' : 'Connecter Steam'));
  }, true);
}
