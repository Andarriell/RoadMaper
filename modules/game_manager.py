"""
Accès aux runs sur le disque, et correspondance catégorie Twitch -> run actif.
"""

import logging
import os
import re
import shutil
import time
from contextlib import contextmanager
from datetime import date

from modules import chrono
from modules.errors import UserError
from modules.file_lock import FileLock
from modules.paths import GAMES_DIR, MAPPING_FILE, TRASH_DIR
from modules.run_model import DATE_FORMAT, normalize, reset_run, slugify
from modules.storage import read_json, write_json

logger = logging.getLogger(__name__)

_FILENAME = re.compile(r"^[a-z0-9_]{1,80}\.json$")
_TRASHED = re.compile(r"^(\d{13})_([a-z0-9_]{1,80}\.json)$")


def is_valid_filename(filename) -> bool:
    """Empêche la traversée de répertoire : aucun séparateur ni point possible."""
    return isinstance(filename, str) and _FILENAME.match(filename) is not None


def _path(filename: str) -> str:
    if not is_valid_filename(filename):
        raise UserError("Run introuvable.", 404)
    return os.path.join(GAMES_DIR, filename)


def game_lock(filename: str) -> FileLock:
    """À tenir pendant tout cycle lecture-modification-écriture d'un run : le
    bot et le dashboard peuvent modifier le même en même temps."""
    return FileLock(_path(filename))


def load_game(filename: str | None) -> dict | None:
    if not is_valid_filename(filename):
        return None
    data = read_json(_path(filename))
    return normalize(data) if isinstance(data, dict) else None


def save_game(filename: str, data: dict):
    write_json(_path(filename), data)


@contextmanager
def edit_game(filename: str, played: bool = True):
    """Modifie un run sous verrou. Rien n'est écrit si le bloc lève une erreur.
    Note au passage le jour de jeu, qui sert à compter les sessions ; played=False
    pour ce qu'un viewer peut déclencher, même hors live."""
    with game_lock(filename):
        data = load_game(filename)
        if data is None:
            raise UserError("Run introuvable.", 404)
        yield data
        today = date.today().strftime(DATE_FORMAT)
        if played and data["run"]["status"] == "en_cours" and today not in data["run"]["days"]:
            data["run"]["days"].append(today)
        save_game(filename, data)


def list_games() -> dict[str, dict]:
    games = {}
    for filename in sorted(os.listdir(GAMES_DIR)):
        if is_valid_filename(filename):
            data = load_game(filename)
            if data:
                games[filename] = data
    return games


def create_game(data: dict) -> str:
    """Enregistre un nouveau run et renvoie son nom de fichier."""
    base = "_".join(filter(None, (slugify(data["game"]), slugify(data["run"]["name"])))) or "run"
    n = 1
    while True:
        filename = f"{base[:70]}{f'_{n}' if n > 1 else ''}.json"
        with game_lock(filename):
            if not os.path.exists(_path(filename)):
                save_game(filename, data)
                return filename
        n += 1


def _trash_path(filename: str) -> str:
    os.makedirs(TRASH_DIR, exist_ok=True)
    return os.path.join(TRASH_DIR, f"{int(time.time() * 1000)}_{filename}")


def reset_game(filename: str, **options):
    """Remet la fiche à zéro, après en avoir gardé une copie dans la corbeille."""
    with edit_game(filename, played=False) as data:
        shutil.copy2(_path(filename), _trash_path(filename))
        reset_run(data, **options)


def delete_game(filename: str):
    """Déplace le run dans la corbeille : une suppression par erreur se rattrape
    depuis la page Jeux."""
    with game_lock(filename):
        if not os.path.exists(_path(filename)):
            raise UserError("Run introuvable.", 404)
        shutil.move(_path(filename), _trash_path(filename))
    with mapping_lock():
        mapping = {k: v for k, v in load_mapping().items() if v != filename}
        write_json(MAPPING_FILE, mapping)


def _split_trash_name(name) -> tuple[int, str] | None:
    """(heure de mise à la corbeille en ms, nom d'origine), ou None si ce n'est pas
    un nom écrit par _trash_path()."""
    match = _TRASHED.match(name) if isinstance(name, str) else None
    return (int(match[1]), match[2]) if match else None


def list_trash() -> list[dict]:
    """Fiches de la corbeille, la plus récente d'abord."""
    sheets = []
    for name in os.listdir(TRASH_DIR) if os.path.isdir(TRASH_DIR) else []:
        parts = _split_trash_name(name)
        data = read_json(os.path.join(TRASH_DIR, name)) if parts else None
        if isinstance(data, dict):
            sheets.append({"id": name, "when": parts[0], "data": normalize(data)})
    return sorted(sheets, key=lambda s: s["when"], reverse=True)


def restore_game(name: str) -> tuple[str, bool]:
    """Ressort une fiche de la corbeille. Renvoie son nom de fichier, et s'il est
    celui d'avant : ses morts, comptées sous ce nom, sont alors toujours là."""
    parts = _split_trash_name(name)
    path = os.path.join(TRASH_DIR, name) if parts else ""
    data = read_json(path) if parts else None
    if not isinstance(data, dict):
        raise UserError("Cette fiche n'est plus dans la corbeille.", 404)
    when, original = parts
    data = normalize(data)
    if data["chrono"]["state"] == "running":
        # Sinon il aurait compté tout le temps passé dans la corbeille.
        data["chrono"].update(elapsed=chrono.elapsed(data["chrono"], when), state="paused")
    with game_lock(original):
        same = not os.path.exists(_path(original))
        if same:
            save_game(original, data)
    filename = original if same else create_game(data)
    os.remove(path)
    return filename, same


# ── Correspondance catégorie Twitch -> run ───────────────────────────────────

def mapping_lock() -> FileLock:
    return FileLock(MAPPING_FILE)


def load_mapping() -> dict:
    mapping = read_json(MAPPING_FILE, {})
    return mapping if isinstance(mapping, dict) else {}


def activate(filename: str):
    """Fait de ce run celui que le bot charge quand la chaîne passe sur ce jeu.
    Couvre toutes les orthographes déjà connues du jeu (« Resident Evil 7:
    Biohazard » et « Resident Evil 7 Biohazard » par exemple)."""
    data = load_game(filename)
    if data is None:
        raise UserError("Run introuvable.", 404)
    with mapping_lock():
        mapping = load_mapping()
        for name, target in list(mapping.items()):
            other = load_game(target)
            if other and other["game"] == data["game"]:
                mapping[name] = filename
        if filename not in mapping.values():
            mapping[data["game"]] = filename
        write_json(MAPPING_FILE, mapping)


def link_category(category: str, filename: str):
    """Associe en plus un nom de catégorie Twitch précis à ce run."""
    with mapping_lock():
        mapping = load_mapping()
        mapping[category] = filename
        write_json(MAPPING_FILE, mapping)
