"""
Lecture et écriture des fichiers JSON.

L'écriture passe par un fichier temporaire puis un remplacement : un lecteur
voit l'ancienne version ou la nouvelle, jamais un fichier à moitié écrit, et
une coupure en pleine écriture ne détruit pas les données.
"""

import json
import logging
import os
import shutil
import threading
import time

logger = logging.getLogger(__name__)

# Sous Windows, remplacer un fichier qu'un autre process est en train de lire
# (ou l'inverse) échoue par PermissionError pendant quelques millisecondes.
_RETRIES = 60
_RETRY_DELAY = 0.01


def _retry(action):
    for attempt in range(_RETRIES):
        try:
            return action()
        except PermissionError:
            if attempt == _RETRIES - 1:
                raise
            time.sleep(_RETRY_DELAY)


def read_json(path: str, default=None):
    """Contenu du fichier, ou default s'il est absent ou illisible. Un fichier
    illisible est d'abord copié en .corrompu : la prochaine écriture
    l'écraserait, et il est souvent réparable à la main."""
    def load():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    try:
        return _retry(load)
    except FileNotFoundError:
        return default
    except ValueError as e:  # JSONDecodeError et UnicodeDecodeError en héritent
        backup = path + ".corrompu"
        logger.warning(f"⚠️ {os.path.basename(path)} illisible ({e}), copie gardée dans {os.path.basename(backup)}.")
        if not os.path.exists(backup):
            shutil.copyfile(path, backup)
        return default


def write_json(path: str, data):
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
            f.flush()
            os.fsync(f.fileno())
        _retry(lambda: os.replace(tmp, path))
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
