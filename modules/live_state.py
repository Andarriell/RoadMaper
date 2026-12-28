"""
Le run en cours, partagé entre le bot et le dashboard.

Avant, chacun avait sa propre idée du jeu en cours, et celle du bot ne changeait
que quand quelqu'un tapait !run. Ce fichier est désormais la seule référence.
"""

import logging
import time

from modules import game_manager
from modules.file_lock import FileLock
from modules.paths import BOT_STATUS_FILE, LIVE_FILE
from modules.storage import read_json, write_json

logger = logging.getLogger(__name__)

# Catégories sans jeu : on y passe en début ou en milieu de live, le run en
# cours reste donc affiché.
NOT_A_GAME = {
    "", "Just Chatting", "Always On", "Animals, Aquariums, and Zoos", "Art", "ASMR", "Beauty & Body Art", "DJs",
    "Fitness & Health", "Food & Drink", "I'm Only Sleeping", "IRL", "Makers & Crafting", "Miniatures & Models", "Music",
    "Politics", "Pools, Hot Tubs, and Beaches", "Science & Technology", "Software and Game Development",
    "Special Events", "Sports", "Talk Shows & Podcasts", "Travel & Outdoors",
}

# Code de sortie du bot quand le relancer ne servirait à rien.
NO_RETRY = 2

HEARTBEAT_SECONDS = 10
_BOT_TIMEOUT = 30


def _lock() -> FileLock:
    return FileLock(LIVE_FILE)


def load() -> dict:
    data = read_json(LIVE_FILE, {})
    return {"current": None, "category": None, **(data if isinstance(data, dict) else {})}


def current_file() -> str | None:
    return load()["current"]


def set_current(filename: str | None):
    """Choix manuel depuis le dashboard."""
    if filename is not None:
        game_manager.activate(filename)
    with _lock():
        write_json(LIVE_FILE, {**load(), "current": filename})


def on_category(category: str) -> bool:
    """Appelé par le bot avec la catégorie lue sur Twitch. Ne réagit qu'à un
    changement, pour ne pas annuler un choix fait à la main dans le dashboard.
    Renvoie True si le run en cours a changé."""
    with _lock():
        state = load()
        if category == state["category"]:
            return False
        previous = state["current"]
        state["category"] = category
        if category not in NOT_A_GAME:
            target = game_manager.load_mapping().get(category)
            # Jeu sans fiche : aucun run en cours, plutôt que d'afficher (et de
            # modifier) la progression d'un autre jeu.
            state["current"] = target if game_manager.load_game(target) else None
        write_json(LIVE_FILE, state)
    logger.info(f"🎮 Catégorie Twitch : {category or 'aucune'}")
    return state["current"] != previous


def unknown_category() -> str | None:
    """Jeu affiché sur Twitch qui n'a encore aucun run, pour proposer de l'ajouter."""
    category = load()["category"]
    if not category or category in NOT_A_GAME:
        return None
    # Une association vers une fiche absente ne compte pas : sans ce contrôle, le
    # jeu ne serait ni chargé, ni proposé à l'ajout.
    if game_manager.load_game(game_manager.load_mapping().get(category)):
        return None
    return category


# ── Présence du bot ──────────────────────────────────────────────────────────

def bot_heartbeat(connected: bool, login: str = "", error: str = "", fix: str = ""):
    """« fix » : ce que seul le streamer peut régler, « compte » ou « chaine »."""
    write_json(BOT_STATUS_FILE, {"seen": time.time(), "connected": connected, "login": login, "error": error, "fix": fix})


def bot_failed(error: str, fix: str = ""):
    """Le bot s'arrête sur une erreur, à montrer dans le dashboard."""
    write_json(BOT_STATUS_FILE, {"seen": 0, "connected": False, "error": error, "fix": fix})


def bot_stopped():
    """Efface l'état : arrêt demandé, ou nouveau départ sans l'ancienne erreur."""
    write_json(BOT_STATUS_FILE, {})


def bot_status() -> dict:
    data = read_json(BOT_STATUS_FILE, {}) or {}
    alive = time.time() - data.get("seen", 0) < _BOT_TIMEOUT
    return {
        "running": alive,
        "connected": alive and bool(data.get("connected")),
        "login": data.get("login", ""),
        "error": data.get("error", ""),
        "fix": data.get("fix", ""),
    }
