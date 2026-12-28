"""
Reprise des données d'une version navigateur par le logiciel.

Rien n'est modifié dans l'ancien dossier. Ce que contenait le logiciel est mis de
côté dans sauvegardes/, jamais effacé.
"""

import logging
import os
import shutil
import tempfile
import time

from modules import paths
from modules.errors import UserError
from modules.storage import read_json

logger = logging.getLogger(__name__)

# À côté de userdata/. Les .txt lus par OBS sont réécrits au lancement.
_FILES = (".env", "death_count_state.json", "timer_state.txt")
_SKIPPED = shutil.ignore_patterns("*.lock", "*.tmp", "bot_status.json")
_BOT_TIMEOUT = 30


def _find_data(folder: str) -> str:
    """userdata/, ou data/ pour une installation d'avant la refonte."""
    for name in ("userdata", "data"):
        path = os.path.join(folder, name)
        if os.path.isdir(os.path.join(path, "games")):
            return path
    raise UserError("Ce dossier n'est pas celui de streamdash. Choisis celui qui contient demarrer.bat.")


def import_from(folder: str):
    if paths.USERDATA_DIR == paths.HOME_DIR:
        raise UserError("Reprise impossible quand STREAMDASH_DATA est défini.")
    source = _find_data(folder)
    if os.path.realpath(source) == os.path.realpath(paths.USERDATA_DIR):
        raise UserError("Ce sont déjà les données du logiciel.")
    status = read_json(os.path.join(source, "bot_status.json"), {}) or {}
    if time.time() - status.get("seen", 0) < _BOT_TIMEOUT:
        raise UserError("L'ancienne version tourne encore. Ferme sa fenêtre noire, attends 30 secondes, puis recommence.")

    # Copie complète d'abord, échange ensuite : un disque plein ou un fichier
    # illisible ne laisse pas une moitié de données.
    staging = tempfile.mkdtemp(prefix="reprise_", dir=paths.HOME_DIR)
    try:
        shutil.copytree(source, os.path.join(staging, "userdata"), ignore=_SKIPPED)
        for name in _FILES:
            if os.path.isfile(os.path.join(folder, name)):
                shutil.copy2(os.path.join(folder, name), staging)
        _swap(staging)
    except OSError as e:
        logger.exception("⚠️ Reprise des données interrompue")
        raise UserError("La copie a échoué, rien n'a été perdu. Réessaie.", 500) from e
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    logger.info("📦 Données de la version navigateur reprises.")


def _swap(staging: str):
    backup = os.path.join(paths.HOME_DIR, "sauvegardes", time.strftime("%Y-%m-%d_%Hh%M%S"))
    os.makedirs(backup)
    moved = []
    try:
        for name in ("userdata", *_FILES):
            if os.path.exists(os.path.join(paths.HOME_DIR, name)):
                os.replace(os.path.join(paths.HOME_DIR, name), os.path.join(backup, name))
                moved.append(name)
        for name in os.listdir(staging):
            os.replace(os.path.join(staging, name), os.path.join(paths.HOME_DIR, name))
    except OSError:
        for name in moved:
            current = os.path.join(paths.HOME_DIR, name)
            if os.path.exists(current):
                os.replace(current, os.path.join(staging, name))
            os.replace(os.path.join(backup, name), current)
        raise
