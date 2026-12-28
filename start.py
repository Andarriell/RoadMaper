"""
Lance tout d'un coup : le dashboard, le bot s'il est configuré, et ouvre le
navigateur. C'est ce qu'exécute demarrer.bat.
"""

import logging
import socket
import threading
import webbrowser

import config
from dashboard import app, bot_process
from modules import twitch_api
from modules.errors import UserError

logger = logging.getLogger("start")

URL = f"http://localhost:{config.DASHBOARD_PORT}"


def _port_taken() -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", config.DASHBOARD_PORT)) == 0


def _after_start():
    webbrowser.open(URL)
    if twitch_api.is_configured() and config.get("TWITCH_CHANNEL"):
        try:
            bot_process.start()
        except UserError as e:
            logger.info(f"Bot non lancé : {e}")


def main():
    if _port_taken():
        logger.warning(f"streamdash semble déjà lancé : {URL} s'ouvre dans ton navigateur. "
                       "Si ce n'est pas lui, ajoute DASHBOARD_PORT=5080 dans le fichier .env.")
        webbrowser.open(URL)
        return
    # Un court délai laisse au serveur le temps d'écouter avant l'ouverture.
    threading.Timer(1.0, _after_start).start()
    app.run()


if __name__ == "__main__":
    main()
