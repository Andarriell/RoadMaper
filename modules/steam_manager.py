"""
Import Steam : recherche d'un jeu et liste de ses succès, sans aucun compte. La
clé Steam du streamer, facultative, ajoute sa bibliothèque et les succès qu'il a
déjà débloqués.
"""

import logging
import re

import requests

from modules.errors import UserError

logger = logging.getLogger(__name__)

API_TIMEOUT = 10
BASE_URL = "https://api.steampowered.com"
SEARCH_URL = "https://store.steampowered.com/api/storesearch/"
_IMAGE = re.compile(r"[\w-]{1,60}\.(?:jpg|jpeg|png|gif)")


class SteamAPIError(UserError):
    """Erreur réseau ou réponse inattendue de l'API Steam."""

    def __init__(self, message: str, status: int = 502):
        super().__init__(message, status)


class SteamProfileError(SteamAPIError):
    """Steam répond, mais pas sur ce que ce joueur a débloqué."""


def search_games(query: str) -> list[dict]:
    """Jeux du magasin Steam qui correspondent à un nom. Sans clé."""
    query = query.strip()[:100]
    if len(query) < 2:
        return []
    try:
        resp = requests.get(SEARCH_URL, params={"term": query, "l": "french", "cc": "fr"}, timeout=API_TIMEOUT)
        resp.raise_for_status()
        items = resp.json().get("items") or []
        return [{"appid": i["id"], "name": i["name"]} for i in items
                if i.get("type") == "app" and not i["name"].lower().endswith("soundtrack")]
    except (requests.RequestException, ValueError, KeyError, AttributeError) as e:
        logger.warning(f"⚠️ Recherche Steam impossible : {type(e).__name__}")
        raise SteamAPIError("La recherche sur Steam ne répond pas. Réessaie dans un instant.") from e


def get_owned_games(api_key: str, steam_id: str) -> list[dict]:
    """Retourne les jeux possédés, triés par temps de jeu décroissant
    (les plus joués — donc les plus probables candidats au stream — en premier)."""
    url = f"{BASE_URL}/IPlayerService/GetOwnedGames/v0001/"
    params = {
        "key": api_key,
        "steamid": steam_id,
        "format": "json",
        "include_appinfo": 1,
        "include_played_free_games": 1,
    }
    try:
        resp = requests.get(url, params=params, timeout=API_TIMEOUT)
        resp.raise_for_status()
    except requests.RequestException as e:
        logger.warning(f"⚠️ Erreur réseau lors de la lecture de la bibliothèque Steam : {type(e).__name__}")
        raise SteamAPIError("Impossible de contacter l'API Steam.") from e

    games = resp.json().get("response", {}).get("games", [])
    games.sort(key=lambda g: g.get("playtime_forever", 0), reverse=True)
    return [
        {
            "appid": g["appid"],
            "name": g.get("name", f"App {g['appid']}"),
            "playtime_forever": g.get("playtime_forever", 0),
        }
        for g in games
    ]


def build_checklist_items(schema: list[dict], player_achievements: dict, descriptions: dict | None = None) -> list[dict]:
    """Fusionne le schéma d'un jeu (noms/descriptions) et l'état du joueur
    (déverrouillé ou non) en items de checklist. ``descriptions`` complète celles
    que le schéma ne donne pas. Fonction pure, testable sans réseau — même logique
    que compute_steam_progress() dans run_formatter.py."""
    descriptions = descriptions or {}
    items = []
    for entry in schema:
        apiname = entry.get("name")
        achieved = bool(player_achievements.get(apiname, 0))
        items.append({
            "name": entry.get("displayName", apiname),
            "desc": entry.get("description") or descriptions.get(apiname, ""),
            "done": achieved,
            "hidden": bool(entry.get("hidden")),
            "icon": _image_name(entry.get("icon")),
            "icon_gray": _image_name(entry.get("icongray")),
        })
    return items


def _image_name(url) -> str:
    """Nom du fichier seul : le dashboard reconstruit l'adresse, qui reste donc
    toujours chez Steam. Vide si le jeu n'a pas d'image pour ce succès."""
    name = url.rpartition("/")[2] if isinstance(url, str) else ""
    return name if _IMAGE.fullmatch(name) else ""


def _public_entries(appid: int) -> list[dict]:
    """Succès d'un jeu tels que Steam les montre à tout le monde. Sans clé."""
    try:
        resp = requests.get(
            f"{BASE_URL}/IPlayerService/GetGameAchievements/v1/",
            params={"appid": appid, "language": "french"},
            timeout=API_TIMEOUT,
        )
        resp.raise_for_status()
        entries = resp.json().get("response", {}).get("achievements", [])
    except (requests.RequestException, ValueError) as e:
        logger.warning(f"⚠️ Liste publique des succès indisponible (appid {appid}) : {type(e).__name__}")
        raise SteamAPIError("Impossible de contacter l'API Steam.") from e
    return [e for e in entries if "internal_name" in e]


def get_hidden_descriptions(appid: int) -> dict[str, str]:
    """Descriptions de tous les succès, y compris les cachés, que le schéma laisse
    vides. Un complément : sans réponse, la liste s'affiche quand même."""
    try:
        return {e["internal_name"]: e.get("localized_desc") or "" for e in _public_entries(appid)}
    except SteamAPIError:
        return {}


def get_public_achievements(appid: int) -> list[dict]:
    """Succès au format checklist, aucun débloqué : seule la clé le dirait."""
    return [{
        "name": e.get("localized_name") or e["internal_name"],
        "desc": e.get("localized_desc") or "",
        "done": False,
        "hidden": bool(e.get("hidden")),
        "icon": _image_name(e.get("icon")),
        "icon_gray": _image_name(e.get("icon_gray")),
    } for e in _public_entries(appid) if not e.get("archived")]


def load_achievements(api_key: str, steam_id: str, appid: int, previous: list[dict] = ()) -> tuple[list[dict], str]:
    """Succès d'un jeu, et une note à montrer si les débloqués n'ont pas pu être
    lus. Dans ce cas, ceux cochés à la main dans ``previous`` le restent."""
    note = "Coche tes succès toi-même, ou ajoute ta clé Steam dans Paramètres pour qu'ils se cochent tout seuls."
    if api_key and steam_id:
        try:
            return get_game_achievements(api_key, steam_id, appid) or [], ""
        except SteamProfileError as e:
            note = f"Coche tes succès toi-même. {e}"
    done = {item["name"] for item in previous if item.get("done")}
    return [{**item, "done": item["name"] in done} for item in get_public_achievements(appid)], note


def get_game_achievements(api_key: str, steam_id: str, appid: int) -> list[dict] | None:
    """Retourne la liste de succès d'un jeu au format checklist, ou None si le
    jeu n'a pas de succès Steam (schéma vide/absent)."""
    schema_url = f"{BASE_URL}/ISteamUserStats/GetSchemaForGame/v2/"
    try:
        resp = requests.get(
            schema_url,
            # l=french : demande les noms/descriptions traduits si le jeu les
            # fournit ; Steam retombe sur l'anglais tout seul sinon (pas de
            # traduction maison à faire côté bot).
            params={"key": api_key, "appid": appid, "format": "json", "l": "french"},
            timeout=API_TIMEOUT,
        )
        resp.raise_for_status()
    except requests.RequestException as e:
        logger.warning(f"⚠️ Erreur réseau lors de la lecture du schéma Steam (appid {appid}) : {type(e).__name__}")
        raise SteamAPIError("Impossible de contacter l'API Steam.") from e

    schema = (
        resp.json()
        .get("game", {})
        .get("availableGameStats", {})
        .get("achievements", [])
    )
    if not schema:
        return None

    achiev_url = f"{BASE_URL}/ISteamUserStats/GetPlayerAchievements/v0001/"
    try:
        resp = requests.get(
            achiev_url,
            params={"key": api_key, "steamid": steam_id, "appid": appid, "format": "json"},
            timeout=API_TIMEOUT,
        )
    except requests.RequestException as e:
        logger.warning(f"⚠️ Erreur réseau lors de la lecture des succès Steam (appid {appid}) : {type(e).__name__}")
        raise SteamAPIError("Impossible de contacter l'API Steam.") from e

    # Steam renvoie un 403 (pas d'erreur réseau) quand le jeu n'est pas
    # possédé sur ce compte ou que le profil est privé pour ce jeu précis —
    # message distinct pour ne pas laisser croire à un problème de connexion.
    if resp.status_code == 403:
        logger.warning(f"⚠️ Accès refusé par Steam pour l'appid {appid} (403).")
        raise SteamProfileError("Steam ne dit pas lesquels sont débloqués : le jeu n'est pas sur ton compte, ou ton profil est privé.")
    if resp.status_code >= 500:
        raise SteamAPIError("Steam a un problème en ce moment, réessaie plus tard.")

    playerstats = resp.json().get("playerstats", {})
    if not playerstats.get("success"):
        error = playerstats.get("error", "profil Steam privé ou jeu jamais lancé")
        logger.warning(f"⚠️ Succès Steam indisponibles pour l'appid {appid} : {error}")
        raise SteamProfileError(f"Steam ne dit pas lesquels sont débloqués : {error}.")

    player_achievements = {
        a["apiname"]: a.get("achieved", 0)
        for a in playerstats.get("achievements", [])
    }
    complete = all(entry.get("description") for entry in schema)
    return build_checklist_items(schema, player_achievements, {} if complete else get_hidden_descriptions(appid))
