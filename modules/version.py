"""
Numéro de version, et recherche d'une version plus récente sur GitHub.
L'installation elle-même est dans updater.py.
"""

import logging
import re
import time

import requests

from modules.errors import UserError

logger = logging.getLogger(__name__)

# Seul endroit à changer pour une nouvelle version : le .exe, l'installateur et
# la recherche de mise à jour le lisent ici.
VERSION = "1.0.0"

_REPO_URL = "https://github.com/Andarriell/RoadMaper"
DOWNLOAD_URL = f"{_REPO_URL}/releases/latest"
_API_URL = "https://api.github.com/repos/Andarriell/RoadMaper/releases/latest"
_CHECK_EVERY = 12 * 3600
_MAX_SIZE = 300 * 1024 * 1024

_latest = ""
_installer: dict | None = None
_checked_at: float | None = None


def _numbers(version: str) -> tuple[int, ...]:
    match = re.fullmatch(r"v?(\d{1,5})\.(\d{1,5})\.(\d{1,5})", version.strip())
    return tuple(map(int, match.groups())) if match else ()


def available() -> str:
    """Numéro de la version plus récente déjà repérée, vide sinon."""
    return _latest if _numbers(_latest) > _numbers(VERSION) else ""


def installer() -> dict | None:
    """Le fichier à installer pour passer à available(), s'il est vérifiable."""
    return _installer if available() else None


def _find_installer(release: dict, tag: str, number: str) -> dict | None:
    """Seul l'installateur de cette version, publié sur ce dépôt, est accepté."""
    name = f"RoadMaper-Installation-{number}.exe"
    for asset in release.get("assets") or []:
        if asset.get("name") != name or asset.get("browser_download_url") != f"{_REPO_URL}/releases/download/{tag}/{name}":
            continue
        size, digest = asset.get("size"), re.fullmatch(r"sha256:([0-9a-f]{64})", str(asset.get("digest")))
        if digest and type(size) is int and 0 < size <= _MAX_SIZE:
            return {"version": number, "name": name, "url": asset["browser_download_url"], "size": size, "sha256": digest[1]}
    return None


def check(force: bool = False) -> str:
    """Interroge GitHub, au plus deux fois par jour sauf demande du streamer."""
    global _latest, _installer, _checked_at
    if not force and _checked_at is not None and time.monotonic() - _checked_at < _CHECK_EVERY:
        return available()
    _checked_at = time.monotonic()
    try:
        r = requests.get(_API_URL, headers={"Accept": "application/vnd.github+json", "User-Agent": "RoadMaper"}, timeout=10)
        if r.status_code == 404:  # aucune version publiée
            return available()
        r.raise_for_status()
        release = r.json()
        tag = str(release.get("tag_name", ""))
        number = ".".join(map(str, _numbers(tag)))
        found = _find_installer(release, tag, number) if number else None
    except (requests.RequestException, ValueError, AttributeError, TypeError) as e:
        logger.info(f"Recherche de mise à jour impossible : {type(e).__name__}")
        raise UserError("Impossible de chercher une mise à jour. Vérifie ta connexion internet.", 502) from e
    # Affiché dans la page : seul un vrai numéro est gardé.
    if number:
        _latest, _installer = number, found
    return available()
