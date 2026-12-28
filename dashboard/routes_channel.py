"""Carrière, jeux prévus et runs terminés de la chaîne."""

from flask import Blueprint, jsonify

from dashboard.web import body
from modules import career_manager
from modules.errors import UserError

bp = Blueprint("channel", __name__)


@bp.post("/api/career")
def api_career():
    p = body()
    return jsonify({"value": career_manager.update_career(p.get("field"), p.get("value"))})


@bp.post("/api/roadmap")
def api_roadmap():
    return jsonify(career_manager.save_roadmap(body()))


@bp.post("/api/legacy")
def api_legacy_add():
    """Ajoute à la main un run terminé avant l'installation du dashboard."""
    p = body()
    game, completion = str(p.get("game") or "").strip(), str(p.get("completion") or "").strip()
    if not game or not completion or len(game) > 100 or len(completion) > 60:
        raise UserError("Indique le jeu et le type de run.")
    if not career_manager.is_valid_date(p.get("started")):
        raise UserError("Date de début attendue au format JJ/MM/AAAA.")
    for key in ("deaths", "sessions"):
        if not isinstance(p.get(key), int) or not 0 <= p[key] <= 1_000_000:
            raise UserError("Morts et sessions doivent être des nombres entiers.")
    run = career_manager.add_run(game, completion, p["deaths"], p["sessions"], p["started"])
    career_manager.record_finished_run(p["deaths"], completion.replace(" ", "") == "100%")
    return jsonify(run), 201
