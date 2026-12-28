"""
RoadMaper en logiciel Windows : le dashboard dans sa propre fenêtre.

C'est le point d'entrée de RoadMaper.exe (voir roadmaper.spec). Le même
programme, appelé avec --bot, fait tourner le bot : il n'y a pas de Python à part.
L'interface est celle du navigateur, servie sur le même port, car OBS lit
l'overlay à cette adresse.
"""

import ctypes
import http.client
import logging
import os
import socket
import subprocess
import sys
import threading
import time

# Avant config, qui y ajoute les identifiants du .env : l'installateur, et le
# RoadMaper qu'il rouvre, n'ont pas à en hériter.
_CLEAN_ENV = {k: v for k, v in os.environ.items() if not k.startswith("_PYI")}

import config
from dashboard import bot_process
from modules import paths, updater, version
from modules.errors import UserError

logger = logging.getLogger("logiciel")

TITLE = "RoadMaper"
WEBVIEW2_URL = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"
_ALREADY_EXISTS = 183

_installer = ""  # mise à jour à lancer après la fermeture


def _message(text: str):
    foreground, warning = 0x10000, 0x30
    ctypes.windll.user32.MessageBoxW(None, text, TITLE, foreground | warning)


def _tell_installer():
    """Verrou au nom fixe, lu par installateur.iss : on ne remplace pas les
    fichiers d'un logiciel ouvert. Windows le libère à la fermeture."""
    ctypes.windll.kernel32.CreateMutexW(None, False, "RoadMaper-ouvert")


def _only_instance() -> bool:
    """Un verrou Windows, libéré tout seul même après un plantage. Un par dossier
    de données, pour pouvoir lancer une instance d'essai à côté."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    name = "roadmaper-" + paths.HOME_DIR.lower().replace("\\", "/")
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel32.CreateMutexW(None, False, name)
    if ctypes.get_last_error() != _ALREADY_EXISTS:
        return True  # gardé ouvert jusqu'à la fin du programme
    # Sans fermeture, notre propre accès maintiendrait le verrou en vie.
    kernel32.CloseHandle(ctypes.c_void_p(handle))
    return False


# ── Port ─────────────────────────────────────────────────────────────────────

def _is_taken(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _is_roadmaper(port: int) -> bool:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        connection.request("GET", "/connexion")
        response = connection.getresponse()
        # Sans mot de passe encore choisi, la version navigateur redirige.
        page = response.read(20_000)
        # streamdash : nom des versions d'avant, qui ont pu rester ouvertes.
        return response.getheader("Location") == "/installation" or b"RoadMaper" in page or b"streamdash" in page
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def _choose_port():
    """Garde le port habituel, qui fait partie du lien d'overlay collé dans OBS.
    N'en change que si un autre programme l'occupe, et le retient."""
    if not _is_taken(config.DASHBOARD_PORT):
        return
    if _is_roadmaper(config.DASHBOARD_PORT):
        raise UserError("RoadMaper tourne déjà dans ton navigateur.\n\n"
                        "Ferme sa fenêtre noire, puis relance le logiciel.")
    old = config.DASHBOARD_PORT
    # 5060 et 5061 sont refusés par les navigateurs.
    free = next((p for p in range(5001, 5060) if not _is_taken(p)), None)
    if free is None:
        raise UserError("Aucun port libre entre 5001 et 5059 : ferme un autre programme et réessaie.")
    config.save({"DASHBOARD_PORT": str(free)})
    config.DASHBOARD_PORT = free
    logger.warning(f"⚠️ Port {old} occupé par un autre programme : RoadMaper passe sur {free}.")
    _message(f"Un autre programme utilise le port {old}. RoadMaper passe sur {free}.\n\n"
             "Si tu avais déjà mis l'overlay dans OBS, recopie son lien depuis la page Overlay OBS.")


def _wait(condition, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.1)
    return condition()


# ── Fenêtre ──────────────────────────────────────────────────────────────────

def _open_window():
    # Importés ici : le bot, qui passe par ce même fichier, n'en a pas besoin.
    import webview
    from webview.platforms import winforms

    from dashboard import app, auth, hotkeys
    from modules import settings_manager

    if not winforms.is_chromium:
        raise UserError("Il manque un composant de Windows, WebView2.\n\n"
                        f"Installe-le depuis cette adresse, puis relance RoadMaper :\n{WEBVIEW2_URL}")

    threading.Thread(target=app.run, name="dashboard", daemon=True).start()
    if not _wait(lambda: _is_taken(config.DASHBOARD_PORT), 20):
        raise RuntimeError("Le dashboard ne répond pas.")

    window = webview.create_window(
        TITLE, auth.window_url(), width=1280, height=860, min_size=(420, 600), text_select=True, zoomable=True,
        background_color=settings_manager.load_settings()["theme"]["colors"]["bg"],
        localization={
            "global.quitConfirmation": "Le bot va quitter le chat et l'overlay OBS va s'arrêter. Fermer quand même ?",
            "windows.fileFilter.allFiles": "Tous les fichiers",
        },
    )

    def before_closing():
        window.confirm_close = not _installer and bot_process.status()["state"] != "stopped"

    def install(path):
        global _installer
        _installer = path
        # Un court délai laisse la page annoncer la fermeture.
        threading.Timer(1.5, window.destroy).start()

    webview.settings["ALLOW_DOWNLOADS"] = True  # export d'un thème
    window.events.closing += before_closing
    updater.install = install
    threading.Thread(target=updater.clean_after_update, daemon=True).start()
    threading.Thread(target=bot_process.start_if_ready, daemon=True).start()
    hotkeys.start()
    webview.start(gui="edgechromium")


def _run():
    config.DESKTOP = True
    _tell_installer()
    if not _only_instance():
        raise UserError("RoadMaper est déjà ouvert : regarde dans la barre des tâches.")
    _choose_port()
    _open_window()
    if _installer:
        _launch_installer()


def _launch_installer():
    """Il attend lui-même la fin de ce programme (voir installateur.iss), puis
    rouvre RoadMaper."""
    bot_process.stop_if_ours()  # le bot est ce même .exe : Windows refuserait de le remplacer
    try:
        subprocess.Popen([_installer, "/MISEAJOUR=1", "/SILENT", "/SP-", "/NORESTART"],
                         cwd=os.path.dirname(_installer), env=_CLEAN_ENV)
    except OSError as e:
        raise UserError("L'installation n'a pas pu démarrer : un antivirus l'a peut-être bloquée.\n\n"
                        f"Rien n'a changé. Tu peux installer la nouvelle version toi-même :\n{version.DOWNLOAD_URL}") from e


def main() -> int:
    if bot_process.BOT_MODE in sys.argv:
        import bot
        return bot.run()
    try:
        _run()
        return 0
    except UserError as e:
        logger.warning(f"⚠️ {e}")
        _message(str(e))
    except Exception:
        logger.exception("⚠️ Le logiciel n'a pas pu démarrer")
        _message(f"RoadMaper n'a pas pu démarrer.\n\nLe détail est dans {os.path.join(paths.LOGS_DIR, 'streambot.log')}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
