"""
Alertes : l'image, le son et le texte qu'une commande du chat montre dans OBS.

Le bot les dépose dans un fichier ; la source OBS « Alertes » vient les y lire et
les montre l'une après l'autre (voir dashboard/static/js/alerts.js).
"""

import time

from modules.file_lock import FileLock
from modules.paths import ALERTS_FILE
from modules.storage import read_json, write_json

# Fournies avec RoadMaper : les dessins sont dans dashboard/static/alertes, les sons
# sont fabriqués par dashboard/static/js/sounds.js.
IMAGES = {
    "crane": "Crâne", "tombe": "Tombe", "fantome": "Fantôme", "brise": "Cœur brisé", "flamme": "Flamme", "bombe": "Bombe",
    "eclair": "Éclair", "epee": "Épée", "trophee": "Trophée", "couronne": "Couronne", "etoile": "Étoile", "piece": "Pièce",
    "coeur": "Cœur", "calme": "Zen", "potion": "Potion", "de": "Dé",
}
SOUNDS = {
    "chute": "Chute", "glas": "Glas", "buzzer": "Buzzer", "grondement": "Grondement", "tonnerre": "Tonnerre",
    "explosion": "Explosion", "epee": "Coup d'épée", "fanfare": "Fanfare", "bravo": "Applaudissements", "piece": "Pièce",
    "magie": "Magie", "bol": "Bol chantant",
}
LIMITS = {"seconds": (2, 30), "volume": (0, 100), "size": (50, 200)}
MAX_TEXT = 80

DEMO = {"image": "etoile", "sound": "magie", "text": "Tes alertes s'affichent ici", "seconds": 60, "volume": 70, "size": 100}

_KEPT = 10
# Au-delà, l'action qui l'a lancée est oubliée : une source rouverte dans OBS ne doit
# pas rejouer ce qui s'est passé pendant qu'elle était fermée.
_FRESH_MS = 30_000


def _now() -> int:
    return int(time.time() * 1000)


def _load() -> dict:
    data = read_json(ALERTS_FILE, {})
    return data if isinstance(data, dict) and "last" in data else {"last": 0, "alerts": []}


def push(alert: dict, text: str, demo: bool = False):
    """L'identifiant est l'heure : il reste croissant même si le fichier est effacé,
    sinon la source OBS attendrait un numéro déjà dépassé."""
    with FileLock(ALERTS_FILE):
        state = _load()
        new_id = max(state["last"] + 1, _now())
        item = {**alert, "text": text, "id": new_id, "demo": demo}
        write_json(ALERTS_FILE, {"last": new_id, "alerts": [*state["alerts"], item][-_KEPT:]})


def since(after: int | None) -> dict:
    """Alertes arrivées après celle-ci. Sans numéro, seulement d'où partir."""
    state = _load()
    oldest = _now() - _FRESH_MS
    fresh = [a for a in state["alerts"] if a["id"] > max(after, oldest)] if after is not None else []
    return {"last": state["last"], "alerts": fresh}
