"""Lance et arrête le bot depuis le dashboard, pour n'avoir qu'une chose à ouvrir."""

import atexit
import os
import subprocess
import sys

from modules import live_state, twitch_api
from modules.errors import UserError
from modules.paths import BASE_DIR

FOLLOW_PARENT = "--suit-le-dashboard"

_process: subprocess.Popen | None = None


def _is_ours() -> bool:
    return _process is not None and _process.poll() is None


def status() -> dict:
    info = live_state.bot_status()
    if info["connected"]:
        state = "connected"
    elif _is_ours():
        state = "starting"
    else:
        state = "running" if info["running"] and not info["error"] else "stopped"
    return {
        "state": state,
        "login": info["login"],
        "error": info["error"] if state == "stopped" else "",
        # Un bot lancé à part (python bot.py) s'arrête dans sa propre fenêtre.
        "can_stop": _is_ours(),
    }


def start():
    global _process
    if _is_ours() or live_state.bot_status()["connected"]:
        raise UserError("Le bot est déjà lancé.")
    if not twitch_api.is_configured():
        raise UserError("Connecte d'abord un compte Twitch dans Paramètres.")
    live_state.bot_stopped()
    # Les messages du bot vont déjà dans logs/streambot.log. Son entrée est un tube
    # tenu par le dashboard : si celui-ci disparaît, même fenêtre fermée d'un coup,
    # le tube se ferme et le bot s'arrête au lieu de rester seul dans le chat.
    _process = subprocess.Popen(
        [sys.executable, os.path.join(BASE_DIR, "bot.py"), FOLLOW_PARENT], cwd=BASE_DIR,
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def stop():
    global _process
    if not _is_ours():
        raise UserError("Ce bot n'a pas été lancé depuis le dashboard : arrête-le dans sa fenêtre.")
    _process.terminate()
    try:
        _process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        _process.kill()
    _process = None
    live_state.bot_stopped()


@atexit.register
def _stop_at_exit():
    if _is_ours():
        stop()
