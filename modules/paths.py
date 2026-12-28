"""
Emplacements des fichiers du projet, au même endroit pour le bot, le dashboard
et les tests.

Tout ce qui appartient au streamer (runs, réglages, carrière, jetons) vit dans
userdata/, que git ignore en entier : une mise à jour du code ne peut donc ni
l'écraser ni le publier.

Dans le logiciel (.exe), ces données vont dans %APPDATA%\\RoadMaper : le dossier
du programme est remplacé en entier à chaque mise à jour.

La variable d'environnement ROADMAPER_DATA redirige l'ensemble vers un autre
dossier : c'est ce qu'utilisent les tests pour ne jamais toucher aux vraies
données, et ça permet de lancer une seconde instance de démonstration.
"""

import os
import shutil
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Vrai dans le .exe fabriqué par PyInstaller.
FROZEN = bool(getattr(sys, "frozen", False))

_override = os.getenv("ROADMAPER_DATA")
if _override:
    HOME_DIR = os.path.abspath(_override)
elif FROZEN:
    HOME_DIR = os.path.join(os.getenv("APPDATA") or os.path.expanduser("~"), "RoadMaper")
else:
    HOME_DIR = BASE_DIR
USERDATA_DIR = HOME_DIR if _override else os.path.join(HOME_DIR, "userdata")

GAMES_DIR = os.path.join(USERDATA_DIR, "games")
TRASH_DIR = os.path.join(USERDATA_DIR, "corbeille")
BRANDING_DIR = os.path.join(USERDATA_DIR, "branding")
MEDIA_DIR = os.path.join(USERDATA_DIR, "medias")
LOGS_DIR = os.path.join(HOME_DIR, "logs")

MAPPING_FILE = os.path.join(USERDATA_DIR, "game_mapping.json")
CAREER_FILE = os.path.join(USERDATA_DIR, "career.json")
LEGACY_FILE = os.path.join(USERDATA_DIR, "legacy.json")
ROADMAP_FILE = os.path.join(USERDATA_DIR, "roadmap.json")
SETTINGS_FILE = os.path.join(USERDATA_DIR, "settings.json")
PRIVATE_FILE = os.path.join(USERDATA_DIR, "private.json")
LIVE_FILE = os.path.join(USERDATA_DIR, "live.json")
ALERTS_FILE = os.path.join(USERDATA_DIR, "alerts.json")
BOT_STATUS_FILE = os.path.join(USERDATA_DIR, "bot_status.json")

ENV_FILE = os.path.join(HOME_DIR, ".env")

# Fichiers texte lus par OBS : ils restent à la racine, car leur chemin est
# déjà enregistré dans les sources OBS des utilisateurs existants.
TIMER_FILE = os.path.join(HOME_DIR, "timer.txt")
TIMER_STATE_FILE = os.path.join(HOME_DIR, "timer_state.txt")
DEATH_COUNT_FILE = os.path.join(HOME_DIR, "death_count.txt")
DEATH_COUNT_STATE_FILE = os.path.join(HOME_DIR, "death_count_state.json")


def prepare_dirs():
    """Crée l'arborescence au premier lancement. Une installation antérieure
    gardait ses données dans data/ : elles sont copiées, jamais déplacées."""
    legacy_dir = os.path.join(BASE_DIR, "data")
    if not _override and not os.path.exists(USERDATA_DIR) and os.path.isdir(os.path.join(legacy_dir, "games")):
        shutil.copytree(legacy_dir, USERDATA_DIR)
    for path in (GAMES_DIR, BRANDING_DIR, LOGS_DIR):
        os.makedirs(path, exist_ok=True)


prepare_dirs()
