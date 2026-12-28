"""
Accès à Twitch : jeton du bot, catégorie de la chaîne, recherche de jeux.

Deux façons de se connecter :
- depuis le dashboard, avec un code à valider sur twitch.tv (« Device Code
  Flow »). Le jeton dure 4 h et se renouvelle tout seul ;
- avec un TWITCH_TOKEN collé dans le .env, comme avant. Lui ne se renouvelle pas.

Les appels sont synchrones ; le bot les lance dans un thread.
"""

import logging
import re
import time

import requests

import config
from modules import private_store
from modules.errors import UserError

logger = logging.getLogger(__name__)

TIMEOUT = 10
SCOPES = "chat:read chat:edit"
_REFRESH_MARGIN = 600  # renouvelle 10 minutes avant l'expiration

# Identifiant de l'application Twitch « RoadMaper » : les streamers n'ont rien à
# déclarer. Ce n'est pas un secret, mais l'application doit rester de type
# « Public ». Ne jamais écrire ici de secret client.
DEFAULT_CLIENT_ID = "7os7g7v7hoh2qv3qy1h1rlnfiraijt"


class TwitchError(UserError):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message, status)


class TwitchAccountError(TwitchError):
    """Réessayer n'y changerait rien : le streamer doit reconnecter son compte
    (« compte ») ou corriger le nom de sa chaîne (« chaine »)."""

    def __init__(self, message: str, status: int = 401, fix: str = "compte"):
        super().__init__(message, status)
        self.fix = fix


def _request(method: str, url: str, **kwargs) -> requests.Response:
    try:
        return requests.request(method, url, timeout=TIMEOUT, **kwargs)
    except requests.RequestException as e:
        logger.warning(f"⚠️ Twitch injoignable : {type(e).__name__}")
        raise TwitchError("Twitch ne répond pas. Vérifie ta connexion internet.") from e


def client_id() -> str:
    return (private_store.load().get("twitch") or {}).get("client_id") or config.get("TWITCH_CLIENT_ID") or DEFAULT_CLIENT_ID


# ── Connexion par code ───────────────────────────────────────────────────────

def start_device_login(app_id: str) -> dict:
    if not re.fullmatch(r"[a-z0-9]{20,40}", app_id or ""):
        raise UserError("L'identifiant client Twitch est une suite d'environ 30 lettres et chiffres.")
    r = _request("POST", "https://id.twitch.tv/oauth2/device", data={"client_id": app_id, "scopes": SCOPES})
    if r.status_code != 200:
        raise TwitchError("Twitch refuse cet identifiant client. Vérifie que l'application est de type « Public ».", 400)
    d = r.json()
    return {k: d[k] for k in ("device_code", "user_code", "verification_uri", "expires_in", "interval")}


def finish_device_login(app_id: str, device_code: str) -> str | None:
    """Renvoie le nom du compte connecté, ou None si l'utilisateur n'a pas
    encore validé le code."""
    r = _request("POST", "https://id.twitch.tv/oauth2/token", data={
        "client_id": app_id, "scopes": SCOPES, "device_code": device_code,
        "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
    })
    if r.status_code != 200:
        if "pending" in r.json().get("message", ""):
            return None
        raise TwitchError("Le code a expiré ou a déjà servi. Recommence la connexion.", 400)
    tokens = r.json()
    login = _validate(tokens["access_token"])["login"]
    with private_store.private_lock():
        private_store.set_twitch(_token_entry(app_id, login, tokens))
    logger.info(f"✅ Compte Twitch connecté : {login}")
    return login


def _token_entry(app_id: str, login: str, tokens: dict) -> dict:
    return {
        "client_id": app_id, "login": login,
        "access_token": tokens["access_token"], "refresh_token": tokens["refresh_token"],
        "expires_at": time.time() + tokens["expires_in"],
    }


def logout():
    with private_store.private_lock():
        private_store.set_twitch(None)


def _validate(token: str) -> dict:
    r = _request("GET", "https://id.twitch.tv/oauth2/validate", headers={"Authorization": f"OAuth {token}"})
    if r.status_code == 401:
        raise TwitchAccountError("La connexion Twitch n'est plus valable.")
    if r.status_code != 200:
        raise _outage(r)
    return r.json()


def _outage(r: requests.Response) -> TwitchError:
    return TwitchError(f"Twitch a répondu par une erreur ({r.status_code}). Réessaie dans un instant.")


# ── Jeton utilisable ─────────────────────────────────────────────────────────

def is_configured() -> bool:
    return bool(private_store.load().get("twitch") or config.get("TWITCH_TOKEN"))


def access_token(force_refresh: bool = False) -> str:
    """Jeton valable, renouvelé si besoin. Un jeton de renouvellement ne sert
    qu'une fois : le bot et le dashboard passent par le même verrou, et le
    second reprend le jeton que le premier vient d'obtenir."""
    twitch = private_store.load().get("twitch")
    if not twitch:
        token = config.get("TWITCH_TOKEN").removeprefix("oauth:")
        if not token:
            raise TwitchAccountError("Aucun compte Twitch connecté.", 400)
        return token
    if not force_refresh and twitch["expires_at"] - time.time() > _REFRESH_MARGIN:
        return twitch["access_token"]

    with private_store.private_lock():
        latest = private_store.load().get("twitch") or twitch
        if latest["access_token"] != twitch["access_token"]:
            return latest["access_token"]
        r = _request("POST", "https://id.twitch.tv/oauth2/token", data={
            "client_id": twitch["client_id"], "grant_type": "refresh_token",
            "refresh_token": twitch["refresh_token"],
        })
        if r.status_code in (400, 401):
            raise TwitchAccountError("La connexion Twitch a expiré.")
        if r.status_code != 200:
            raise _outage(r)  # panne chez Twitch : le compte, lui, est toujours bon
        entry = _token_entry(twitch["client_id"], twitch["login"], r.json())
        private_store.set_twitch(entry)
        logger.info("🔑 Jeton Twitch renouvelé.")
        return entry["access_token"]


def account() -> dict:
    """Compte lié au jeton : {login, client_id}. Interroge Twitch."""
    data = _validate(access_token())
    if not set(SCOPES.split()) <= set(data.get("scopes") or []):
        raise TwitchAccountError("Ce compte n'a pas donné le droit de lire et d'écrire dans le chat.")
    return {"login": data["login"], "client_id": data["client_id"]}


# ── API ──────────────────────────────────────────────────────────────────────

def _helix(path: str, params: dict) -> list[dict]:
    def call(token):
        return _request("GET", f"https://api.twitch.tv/helix/{path}", params=params,
                        headers={"Client-ID": client_id(), "Authorization": f"Bearer {token}"})

    r = call(access_token())
    if r.status_code == 401 and private_store.load().get("twitch"):
        r = call(access_token(force_refresh=True))
    if r.status_code == 401:
        raise TwitchAccountError("Twitch refuse la connexion.")
    if r.status_code != 200:
        logger.warning(f"⚠️ Erreur API Twitch ({path}) : {r.status_code}")
        raise _outage(r)
    return r.json().get("data", [])


def _cover(url: str) -> str:
    return re.sub(r"(-\{width\}x\{height\}|-\d+x\d+)\.jpg$", "-285x380.jpg", url or "")


def search_categories(query: str) -> list[dict]:
    query = query.strip()[:100]
    if not query:
        return []
    results = _helix("search/categories", {"query": query, "first": 12})
    return [{"name": g["name"], "cover": _cover(g.get("box_art_url", ""))} for g in results]


_broadcaster_ids: dict[str, str] = {}


def channel_category(channel: str) -> str:
    """Catégorie actuelle de la chaîne ('' si aucune)."""
    channel = channel.lower().lstrip("#")
    if channel not in _broadcaster_ids:
        users = _helix("users", {"login": channel})
        if not users:
            raise TwitchAccountError(f"La chaîne « {channel} » n'existe pas sur Twitch.", 404, fix="chaine")
        _broadcaster_ids[channel] = users[0]["id"]
    data = _helix("channels", {"broadcaster_id": _broadcaster_ids[channel]})
    return data[0].get("game_name", "") if data else ""
