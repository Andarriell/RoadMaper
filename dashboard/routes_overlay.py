"""
Overlay à ajouter dans OBS comme source navigateur.

OBS ne sait pas remplir une page de connexion : le lien contient une clé
dédiée, en lecture seule, qui ne donne accès à rien d'autre (voir auth.py).
"""

from flask import Blueprint, jsonify, render_template

from dashboard.web import deaths
from modules import chrono, game_manager, live_state
from modules.run_model import nightmare_on, progress
from modules.settings_manager import load_settings
from modules.timer_manager import read_remaining

bp = Blueprint("overlay", __name__)


@bp.get("/overlay")
def page():
    return render_template("overlay.html")


@bp.get("/api/overlay")
def state():
    filename = live_state.current_file()
    data, settings = game_manager.load_game(filename), load_settings()
    return jsonify({
        "now": chrono.now_ms(),
        "theme": settings["theme"],
        "overlay": settings["overlay"],
        "timer": read_remaining(),
        "run": data and {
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
