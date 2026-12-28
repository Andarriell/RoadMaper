"""
Secrets générés par l'application (et non saisis par l'utilisateur) : clé de
session du dashboard, clé de l'overlay OBS, jetons Twitch renouvelables.
Séparés des réglages, qui eux peuvent être exportés et partagés.
"""

import secrets

from modules.file_lock import FileLock
from modules.logging_setup import register_secret
from modules.paths import PRIVATE_FILE
from modules.storage import read_json, write_json


def private_lock() -> FileLock:
    return FileLock(PRIVATE_FILE)


def load() -> dict:
    data = read_json(PRIVATE_FILE, {}) or {}
    twitch = data.get("twitch") or {}
    for value in (data.get("session_secret"), data.get("overlay_key"),
                  twitch.get("access_token"), twitch.get("refresh_token")):
        register_secret(value)
    return data


def _get_or_create(name: str) -> str:
    value = load().get(name)
    if value:
        return value
    with private_lock():
        data = load()  # un autre process a pu la créer entre-temps
        if not data.get(name):
            data[name] = secrets.token_urlsafe(32)
            write_json(PRIVATE_FILE, data)
        return data[name]


def session_secret() -> str:
    return _get_or_create("session_secret")


def overlay_key() -> str:
    return _get_or_create("overlay_key")


def renew_overlay_key() -> str:
    """Invalide l'ancien lien d'overlay (utile s'il a été montré à l'écran)."""
    with private_lock():
        data = load()
        data["overlay_key"] = secrets.token_urlsafe(32)
        write_json(PRIVATE_FILE, data)
        return data["overlay_key"]


def set_twitch(tokens: dict | None):
    """À appeler sous private_lock()."""
    data = load()
    if tokens:
        data["twitch"] = tokens
    else:
        data.pop("twitch", None)
    write_json(PRIVATE_FILE, data)
    load()  # enregistre les nouveaux jetons parmi les valeurs à masquer
