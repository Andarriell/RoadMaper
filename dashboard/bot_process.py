"""
Lance, arrête et surveille le bot depuis le dashboard, pour n'avoir qu'une chose
à ouvrir. Un bot qui tombe est relancé tout seul, sauf si seul le streamer peut
régler le problème (compte à reconnecter, chaîne mal écrite).
"""

import atexit
import logging
import os
import subprocess
import sys
import threading
import time

import config
from modules import live_state, twitch_api
from modules.errors import UserError
from modules.paths import BASE_DIR, FROZEN

logger = logging.getLogger(__name__)

FOLLOW_PARENT = "--suit-le-dashboard"
BOT_MODE = "--bot"

RETRY_DELAYS = (5, 15, 30, 60)  # secondes ; le dernier se répète
_STABLE = 300  # au-delà, une nouvelle panne n'est plus la suite de la précédente

_lock = threading.RLock()
_process: subprocess.Popen | None = None
_next_try: threading.Timer | None = None
_failures = 0


def _is_ours() -> bool:
    return _process is not None and _process.poll() is None


def _is_wanted() -> bool:
    """Lancé par nous, ou sur le point de l'être."""
    return _is_ours() or _next_try is not None


def status() -> dict:
    info = live_state.bot_status()
    if info["connected"]:
        state = "connected"
    elif _next_try or (_is_ours() and (info["error"] or info["login"])):
        state = "retrying"
    elif _is_ours():
        state = "starting"
    else:
        state = "running" if info["running"] else "stopped"
    return {
        "state": state,
        "login": info["login"],
        "error": info["error"] or ("La connexion au chat est coupée." if state == "retrying" else ""),
        "fix": info["fix"],
        "configured": twitch_api.is_configured(),
        # Un bot lancé à part (python bot.py) s'arrête dans sa propre fenêtre.
        "can_stop": _is_wanted(),
    }


def _command() -> list[str]:
    # Dans le logiciel il n'y a pas de Python à part : le même .exe sert aux deux.
    program = [sys.executable, BOT_MODE] if FROZEN else [sys.executable, os.path.join(BASE_DIR, "bot.py")]
    return [*program, FOLLOW_PARENT]


def start_if_ready():
    """Au lancement de RoadMaper : démarre le bot s'il est configuré."""
    if twitch_api.is_configured() and config.get("TWITCH_CHANNEL"):
        try:
            start()
        except UserError as e:
            logger.info(f"Bot non lancé : {e}")


def start():
    global _failures
    with _lock:
        if live_state.bot_status()["connected"] or (_is_ours() and not _failures):
            raise UserError("Le bot est déjà lancé.")
        if not twitch_api.is_configured():
            raise UserError("Connecte d'abord un compte Twitch dans Paramètres.")
        _cancel_next_try()
        if _is_ours():
            return  # un nouvel essai est justement en cours
        live_state.bot_stopped()
        _failures = 0
        _launch()


def _launch():
    global _process
    # Les messages du bot vont déjà dans logs/streambot.log. Son entrée est un tube
    # tenu par le dashboard : si celui-ci disparaît, même fenêtre fermée d'un coup,
    # le tube se ferme et le bot s'arrête au lieu de rester seul dans le chat.
    _process = subprocess.Popen(
        _command(), cwd=BASE_DIR,
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    threading.Thread(target=_watch, args=(_process,), daemon=True).start()


def _watch(process: subprocess.Popen):
    """Attend la fin du bot et programme un nouvel essai si elle n'est pas voulue."""
    global _process, _next_try, _failures
    started = time.monotonic()
    code = process.wait()
    with _lock:
        if process is not _process:
            return  # arrêté exprès, ou déjà remplacé
        _process = None
        if code in (0, live_state.NO_RETRY):
            return
        info = live_state.bot_status()
        if info["running"] or not info["error"]:
            # Planté sans prévenir : son dernier signe de vie le dit encore connecté,
            # et le suivant refuserait de démarrer à côté de lui.
            live_state.bot_failed("Le bot s'est arrêté tout seul.")
        if time.monotonic() - started > _STABLE:
            _failures = 0
        delay = RETRY_DELAYS[min(_failures, len(RETRY_DELAYS) - 1)]
        _failures += 1
        logger.warning(f"⚠️ Bot arrêté (code {code}) : nouvel essai dans {delay} s.")
        _next_try = threading.Timer(delay, _retry)
        _next_try.daemon = True
        _next_try.start()


def _retry():
    global _next_try
    with _lock:
        if _next_try is not threading.current_thread():
            return  # annulé pendant qu'il démarrait
        _next_try = None
        # L'erreur reste affichée jusqu'à ce que le bot soit de retour dans le chat.
        _launch()


def _cancel_next_try():
    global _next_try
    if _next_try:
        _next_try.cancel()
        _next_try = None


def stop():
    global _process
    with _lock:
        if not _is_wanted():
            raise UserError("Ce bot n'a pas été lancé depuis le dashboard : arrête-le dans sa fenêtre.")
        _cancel_next_try()
        process, _process = _process, None
    if process:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
    live_state.bot_stopped()


def restart():
    """Après un changement de compte ou de chaîne : le bot les lit au démarrage."""
    stop_if_ours()
    start_if_ready()


def restart_if_wanted():
    """Comme restart(), mais laisse éteint un bot que le streamer a arrêté."""
    if _is_wanted() or live_state.bot_status()["error"]:
        restart()


@atexit.register
def stop_if_ours():
    if _is_wanted():
        stop()
