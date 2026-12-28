"""
Configuration centralisée du bot et du dashboard.

Les identifiants viennent du fichier .env. Aucun n'est obligatoire au
chargement : le dashboard doit pouvoir démarrer sans rien pour proposer
l'assistant de première configuration. Chaque point d'entrée vérifie ce dont il
a besoin.
"""

import os
import sys

from dotenv import load_dotenv, set_key

from modules import paths
from modules.logging_setup import register_secret, setup_logging

# La console Windows utilise cp1252 par défaut, qui ne sait pas encoder les
# emojis des logs : on force UTF-8 avant le moindre message.
if sys.stdout is not None and (sys.stdout.encoding or "").lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

setup_logging(paths.LOGS_DIR)
load_dotenv(paths.ENV_FILE)

DASHBOARD_PORT = int(os.getenv("DASHBOARD_PORT") or 5000)

# Mis à True par logiciel.py quand le dashboard s'affiche dans sa propre fenêtre.
DESKTOP = False

_SECRET_NAMES = ("TWITCH_TOKEN", "DASHBOARD_PASSWORD", "STEAM_API_KEY")


def get(name: str) -> str:
    """Valeur d'une variable du .env, ou chaîne vide si elle n'est pas définie."""
    return (os.getenv(name) or "").strip()


def save(values: dict[str, str]):
    """Enregistre des variables dans le .env et les applique tout de suite.
    Un retour à la ligne permettrait d'injecter une autre variable : refusé."""
    for value in values.values():
        if any(ord(c) < 32 for c in value):
            raise ValueError("Caractère non autorisé dans une valeur de configuration.")
    if not os.path.exists(paths.ENV_FILE):
        open(paths.ENV_FILE, "w", encoding="utf-8").close()
    for name, value in values.items():
        set_key(paths.ENV_FILE, name, value, encoding="utf-8")
        os.environ[name] = value
    _register_secrets()


def _register_secrets():
    for name in _SECRET_NAMES:
        register_secret(get(name))


_register_secrets()
