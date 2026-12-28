"""
Gestion du compteur de morts.
Stockage JSON interne + .txt pour overlay OBS.
"""

import json
import logging
import os

from config import DEATH_COUNT_FILE, DEATH_COUNT_STATE_FILE
from modules.file_lock import FileLock

logger = logging.getLogger(__name__)

_STATE_FILE = DEATH_COUNT_STATE_FILE
LOCK_TIMEOUT = 5  # secondes d'attente maximum si l'autre process écrit


class DeathCounter:
    """Le bot et le dashboard ont chacun leur instance, dans deux process
    séparés. Aucun total n'est gardé en mémoire : le fichier d'état est la
    seule source de vérité, sinon chacun afficherait son propre compte."""

    def __init__(self):
        self._lock = FileLock(_STATE_FILE, timeout=LOCK_TIMEOUT)
        try:
            with self._lock:
                self._write_display(self._load())
        except TimeoutError:
            # Verrou laissé par un crash récent : on démarre quand même, il
            # sera récupéré par FileLock une fois périmé.
            logger.warning("⚠️ Compteur de morts verrouillé au démarrage, affichage OBS non rafraîchi.")

    @property
    def count(self) -> int:
        """Total actuel, relu sous verrou pour ne pas tomber sur un fichier
        à moitié écrit par l'autre process."""
        with self._lock:
            return self._load()

    def _load(self) -> int:
        if os.path.exists(_STATE_FILE):
            try:
                with open(_STATE_FILE, "r") as f:
                    data = json.load(f)
                    return int(data.get("count", 0))
            except (json.JSONDecodeError, ValueError, OSError):
                logger.warning(f"⚠️ {_STATE_FILE} corrompu, compteur remis à 0.")
                return 0
        return 0

    def _save(self, value: int):
        try:
            with open(_STATE_FILE, "w") as f:
                json.dump({"count": value}, f)
        except OSError as e:
            logger.warning(f"⚠️ Impossible d'écrire {_STATE_FILE} : {e}")

    def _write_display(self, value: int):
        try:
            with open(DEATH_COUNT_FILE, "w") as f:
                f.write(str(value))
        except OSError as e:
            logger.warning(f"⚠️ Impossible d'écrire {DEATH_COUNT_FILE} : {e}")

    def _update(self, compute) -> int:
        """Lecture-modification-écriture sous un seul verrou. Le fichier OBS est
        écrit sous ce même verrou, pour ne jamais afficher un total dépassé."""
        with self._lock:
            value = compute(self._load())
            self._save(value)
            self._write_display(value)
        return value

    def increment(self) -> int:
        return self._update(lambda n: n + 1)

    def decrement(self) -> int:
        return self._update(lambda n: max(0, n - 1))

    def reset(self):
        self._update(lambda n: 0)
