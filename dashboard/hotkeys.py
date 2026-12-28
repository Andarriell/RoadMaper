"""
Écoute les raccourcis choisis par le streamer, même quand le jeu est au premier
plan. Logiciel Windows seulement.

RegisterHotKey demande à Windows d'être prévenu pour quelques touches précises.
Un espion de clavier (« hook ») les lirait toutes : c'est ce que cherchent les
antivirus et les anti-triche des jeux.
"""

import ctypes
import logging
import threading

from dashboard.web import deaths
from modules import chrono, game_manager, live_state
from modules.errors import UserError
from modules.hotkeys import ACTIONS, parse
from modules.run_model import update_field
from modules.settings_manager import load_settings

logger = logging.getLogger(__name__)

_WM_HOTKEY, _WM_RELOAD = 0x0312, 0x8000
_MOD_CONTROL, _MOD_SHIFT, _MOD_NOREPEAT = 0x2, 0x4, 0x4000
_CAPTURE_SECONDS = 20

_thread_id = 0
_registered: dict[int, str] = {}  # numéro donné à Windows → action
_refused: list[str] = []          # actions dont la touche est prise ailleurs
_applied = threading.Event()
_capturing: threading.Timer | None = None


# ── Actions ──────────────────────────────────────────────────────────────────

def run_action(action: str, now: int):
    """Même effet que les boutons de la page En direct, sur le run en cours."""
    if action in ("death", "undeath"):
        (deaths.increment if action == "death" else deaths.decrement)()
        return
    filename = live_state.current_file()
    if game_manager.load_game(filename) is None:
        raise UserError("Aucun run en cours.")
    with game_manager.edit_game(filename) as data:
        if data["modules"]["chrono"]:
            _drive_chrono(data, action, now)
        elif data["modules"]["steps"]:
            step = data["current_step"] + (1 if action == "step" else -1)
            if 0 <= step <= len(data["steps"]):
                update_field(data, "current_step", step)


def _drive_chrono(data: dict, action: str, now: int):
    if action == "back":
        chrono.apply(data, "undo", now)
        return
    # Run terminé : la touche ne fait rien, un appui de trop effacerait le temps
    # qui vient de s'afficher.
    wanted = {"idle": "start", "running": "split", "paused": "resume"}.get(data["chrono"]["state"])
    if wanted:
        chrono.apply(data, wanted, now)


def _pressed(action: str):
    now = chrono.now_ms()  # avant d'attendre un verrou, pour ne pas fausser le temps
    try:
        run_action(action, now)
    except (UserError, TimeoutError) as e:
        logger.info(f"⌨️ Raccourci « {ACTIONS[action]} » sans effet : {e}")
    except Exception:
        logger.exception("⚠️ Raccourci clavier en erreur")


# ── Écoute ───────────────────────────────────────────────────────────────────

def start():
    threading.Thread(target=_listen, name="raccourcis", daemon=True).start()


def _listen():
    global _thread_id
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    message = wintypes.MSG()
    user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)  # crée la file de messages
    _thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
    _register(user32)
    while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
        if message.message == _WM_HOTKEY and message.wParam in _registered:
            _pressed(_registered[message.wParam])
        elif message.message == _WM_RELOAD:
            _register(user32)


def _register(user32):
    """Applique les réglages. Windows n'accepte ces appels que depuis le fil qui écoute."""
    global _refused
    for number in _registered:
        user32.UnregisterHotKey(None, number)
    _registered.clear()
    refused = []
    shortcuts = {} if _capturing else {a: s for a, s in load_settings()["hotkeys"].items() if s}
    for action, (modifiers, code) in _wanted(shortcuts):
        number = len(_registered) + 1
        if user32.RegisterHotKey(None, number, modifiers | _MOD_NOREPEAT, code):
            _registered[number] = action
        elif shortcuts[action] and (modifiers, code) == _exact(shortcuts[action]):
            refused.append(action)
    _refused = refused
    _applied.set()


def _exact(shortcut: str) -> tuple[int, int]:
    ctrl, shift, code = parse(shortcut)
    return (_MOD_CONTROL if ctrl else 0) | (_MOD_SHIFT if shift else 0), code


def _wanted(shortcuts: dict) -> list[tuple[str, tuple[int, int]]]:
    """Touches à réserver. Windows distingue F9 et Maj+F9 : une touche choisie seule
    doit aussi marcher pendant que le joueur court ou s'accroupit (Maj, Ctrl)."""
    wanted = {_exact(shortcut): action for action, shortcut in shortcuts.items()}
    for action, shortcut in shortcuts.items():
        modifiers, code = _exact(shortcut)
        if not modifiers:
            for held in (_MOD_SHIFT, _MOD_CONTROL, _MOD_SHIFT | _MOD_CONTROL):
                wanted.setdefault((held, code), action)
    return [(action, keys) for keys, action in wanted.items()]


def reload(capture: bool = False) -> list[str]:
    """Relit les réglages et renvoie les actions dont la touche est déjà prise par
    un autre programme. « capture » libère les touches le temps d'en choisir une :
    sinon, une touche déjà réservée n'arriverait pas à la page."""
    global _capturing
    if _capturing:
        _capturing.cancel()
        _capturing = None
    if capture:
        # Si la page se ferme pendant le choix, les raccourcis reviennent seuls.
        _capturing = threading.Timer(_CAPTURE_SECONDS, reload)
        _capturing.daemon = True
        _capturing.start()
    if not _thread_id:
        return []
    _applied.clear()
    ctypes.windll.user32.PostThreadMessageW(_thread_id, _WM_RELOAD, 0, 0)
    _applied.wait(2)
    return _refused
