"""
Configuration centralisée du logging (console + fichier tournant).
Garde une sortie console lisible en live tout en conservant un historique sur
disque pour déboguer après coup, quand personne n'était devant l'écran.
"""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler

_configured = False
_secrets: set[str] = set()


def register_secret(value: str | None):
    """Déclare une valeur à masquer dans tous les logs. Les bibliothèques
    écrivent parfois nos secrets à notre place : requests met la clé Steam dans
    l'URL de ses erreurs, twitchio affiche le token quand la connexion échoue.
    La console étant parfois visible en stream, on masque à la sortie."""
    if value and len(value) >= 6:
        _secrets.add(value)
        _secrets.add(value.removeprefix("oauth:"))


class _RedactingFormatter(logging.Formatter):
    def format(self, record):
        text = super().format(record)
        for secret in _secrets:
            text = text.replace(secret, "***")
        return text


def setup_logging(logs_dir: str, level: int = logging.INFO):
    global _configured
    if _configured:
        return
    _configured = True

    os.makedirs(logs_dir, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(level)

    if sys.stderr is not None:  # le logiciel n'a pas de console
        console = logging.StreamHandler()
        console.setFormatter(_RedactingFormatter("%(asctime)s %(message)s", datefmt="%H:%M:%S"))
        root.addHandler(console)

    file_handler = RotatingFileHandler(
        os.path.join(logs_dir, "streambot.log"),
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(_RedactingFormatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
    root.addHandler(file_handler)

    # Le dashboard s'actualise en continu : une ligne par requête noierait les
    # vraies informations. Les erreurs restent loguées.
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
