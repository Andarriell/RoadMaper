"""
Overlay à ajouter dans OBS comme source navigateur.

OBS ne sait pas remplir une page de connexion : le lien contient une clé
dédiée, en lecture seule, qui ne donne accès à rien d'autre (voir auth.py).
"""

import time

from flask import Blueprint, jsonify, render_template, request

from dashboard.web import body, deaths
from modules import chrono, game_manager, live_state
from modules.run_model import empty_chrono, nightmare_on, progress
from modules.settings_manager import load_settings
from modules.timer_manager import read_remaining

bp = Blueprint("overlay", __name__)

DEMO_SECONDS = 300
_demo_until = 0.0

# Sans run en direct, l'overlay est vide : le streamer qui vient de l'ajouter dans
# OBS le croirait cassé, et ne pourrait pas le placer.
DEMO_RUN = {
    "game": "Ton jeu", "name": "Exemple",
    "modules": {"death": True, "steps": True, "collectibles": True, "chrono": False, "attempts": False, "checklist": False},
    "steps": [{"name": "Prologue", "type": "story"}, {"name": "Le vieux moulin", "type": "story"},
              {"name": "Le gardien", "type": "boss"}, {"name": "La crypte", "type": "story"}, {"name": "Fin", "type": "ending"}],
    "current_step": 2, "chrono": empty_chrono(), "attempts": {"count": 0, "best_step": 0},
    "collectibles": {"boss": {"label": "Boss", "icon": "", "current": 3, "total": 12}},
    "progress": {"done": 2, "total": 5, "pct": 40, "unit": "étapes"}, "deaths": 7, "nightmare": False,
}


@bp.get("/overlay")
def page():
    return render_template("overlay.html")


@bp.post("/api/overlay/demo")
def api_demo():
    """Montre l'exemple dans OBS quelques minutes. Un vrai run en direct passe
    toujours avant."""
    global _demo_until
    _demo_until = time.monotonic() + DEMO_SECONDS if body().get("on") is True else 0.0
    return jsonify({"seconds": DEMO_SECONDS})


@bp.get("/api/overlay")
def state():
    filename = live_state.current_file()
    data, settings = game_manager.load_game(filename), load_settings()
    if data is None:
        # « demo » : l'aperçu de la page Overlay OBS, sans rien changer dans OBS.
        demo = request.args.get("demo") == "1" or time.monotonic() < _demo_until
        return jsonify({**_common(settings), "run": DEMO_RUN if demo else None})
    return jsonify({
        **_common(settings),
        "run": {
            "game": data["game"],
            "name": data["run"]["name"],
            "modules": data["modules"],
            "steps": [{k: s.get(k) for k in ("name", "type", "boss")} for s in data["steps"]],
            "current_step": data["current_step"],
            "chrono": data["chrono"],
            "attempts": data["attempts"],
            "collectibles": data["collectibles"],
            "progress": progress(data),
            "deaths": deaths.get(filename),
            "nightmare": nightmare_on(data),
        },
    })


def _common(settings: dict) -> dict:
    return {
        "now": chrono.now_ms(),
        "theme": settings["theme"],
        "overlay": settings["overlay"],
        "timer": read_remaining(),
        "labels": {key: settings["chat"][key]["label"] for key in ("norage", "nightmare")},
    }
