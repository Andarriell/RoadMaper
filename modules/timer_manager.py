"""
Timer prolongé par le chat (compte à rebours affiché dans OBS).
Version async : tourne dans la boucle d'événements du bot. Le dashboard et
l'overlay lisent le temps restant dans le fichier d'état.
"""

import asyncio
import logging

from modules.paths import TIMER_FILE, TIMER_STATE_FILE

logger = logging.getLogger(__name__)


def format_seconds(seconds: int) -> str:
    minutes, seconds = divmod(max(seconds, 0), 60)
    return f"{minutes:02d}:{seconds:02d}"


def read_remaining() -> int | None:
    """Secondes restantes, ou None si le fichier est absent ou en cours d'écriture."""
    try:
        with open(TIMER_STATE_FILE, "r") as f:
            return max(0, int(f.read().strip()))
    except (ValueError, OSError):
        return None


class TimerManager:
    def __init__(self):
        self.remaining_seconds = read_remaining() or 0
        self._task: asyncio.Task | None = None

    def _write(self):
        for path, content in ((TIMER_STATE_FILE, str(self.remaining_seconds)),
                              (TIMER_FILE, format_seconds(self.remaining_seconds))):
            try:
                with open(path, "w") as f:
                    f.write(content)
            except OSError as e:
                logger.warning(f"⚠️ Impossible d'écrire {path} : {e}")

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    def add_time(self, seconds: int, maximum: int | None = None) -> int:
        """Ajoute du temps, plafonné à maximum. Renvoie le temps réellement
        ajouté. Un temps déjà au-dessus du plafond n'est jamais raccourci."""
        target = self.remaining_seconds + seconds
        if maximum:
            target = max(self.remaining_seconds, min(target, maximum))
        added = target - self.remaining_seconds
        self.remaining_seconds = target
        self._write()
        self.start()
        return added

    def start(self):
        if self.remaining_seconds > 0 and not self.is_running:
            self._task = asyncio.create_task(self._run())

    async def _run(self):
        while self.remaining_seconds > 0:
            await asyncio.sleep(1)
            self.remaining_seconds -= 1
            self._write()
        logger.info("⏳ Timer terminé : 00:00")

    def resume_if_needed(self):
        self._write()
        self.start()

    def reset(self):
        """Annule aussi la tâche de décompte, sinon elle écraserait la remise à
        zéro à la seconde suivante."""
        if self.is_running:
            self._task.cancel()
        self.remaining_seconds = 0
        self._write()
