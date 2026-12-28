"""
Compteur de morts, un total par run, et le .txt lu par l'overlay OBS.

Le bot et le dashboard ont chacun leur instance, dans deux process séparés.
Aucun total n'est gardé en mémoire : le fichier d'état est la seule source de
vérité, sinon chacun afficherait son propre compte.
"""

import logging

from modules import live_state
from modules.file_lock import FileLock
from modules.paths import DEATH_COUNT_FILE, DEATH_COUNT_STATE_FILE
from modules.storage import read_json, write_json

logger = logging.getLogger(__name__)

LOCK_TIMEOUT = 5  # secondes d'attente maximum si l'autre process écrit
_NO_RUN = ""  # morts comptées sans run en cours


class DeathCounter:
    def __init__(self):
        self._lock = FileLock(DEATH_COUNT_STATE_FILE, timeout=LOCK_TIMEOUT)
        try:
            self.refresh_display()
        except TimeoutError:
            # Verrou laissé par un crash récent : on démarre quand même, il
            # sera récupéré par FileLock une fois périmé.
            logger.warning("⚠️ Compteur de morts verrouillé au démarrage, affichage OBS non rafraîchi.")

    @staticmethod
    def _load() -> dict[str, int]:
        data = read_json(DEATH_COUNT_STATE_FILE, {})
        if not isinstance(data, dict):
            return {}
        runs = data.get("runs")
        if isinstance(runs, dict):
            return {k: v for k, v in runs.items() if isinstance(v, int)}
        # Ancien format : un seul total, sans savoir à quel run il appartient.
        return {_NO_RUN: data["count"]} if isinstance(data.get("count"), int) else {}

    @staticmethod
    def _write_display(value: int):
        try:
            with open(DEATH_COUNT_FILE, "w") as f:
                f.write(str(value))
        except OSError as e:
            logger.warning(f"⚠️ Impossible d'écrire {DEATH_COUNT_FILE} : {e}")

    def refresh_display(self):
        """À appeler quand le run en cours change : OBS affiche alors son total."""
        with self._lock:
            self._write_display(self._load().get(live_state.current_file() or _NO_RUN, 0))

    @property
    def count(self) -> int:
        """Morts du run en cours."""
        return self.get(live_state.current_file())

    def get(self, filename: str | None) -> int:
        return self._load().get(filename or _NO_RUN, 0)

    def all(self) -> dict[str, int]:
        return self._load()

    def _update(self, compute, filename: str | None) -> int:
        """Lecture-modification-écriture sous un seul verrou. Le fichier OBS est
        écrit sous ce même verrou, pour ne jamais afficher un total dépassé."""
        current = live_state.current_file()
        key = (current if filename is None else filename) or _NO_RUN
        with self._lock:
            counts = self._load()
            counts[key] = max(0, compute(counts.get(key, 0)))
            write_json(DEATH_COUNT_STATE_FILE, {"runs": counts})
            if key == (current or _NO_RUN):
                self._write_display(counts[key])
        return counts[key]

    def increment(self, filename: str | None = None) -> int:
        return self._update(lambda n: n + 1, filename)

    def decrement(self, filename: str | None = None) -> int:
        return self._update(lambda n: n - 1, filename)

    def reset(self, filename: str | None = None) -> int:
        return self._update(lambda n: 0, filename)
