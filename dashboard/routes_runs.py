"""Jeux et runs : liste, création, progression, chrono, morts, fin de run."""

from flask import Blueprint, jsonify, request

import config
from dashboard import bot_process
from dashboard.web import body, deaths
from modules import career_manager, chrono, game_manager, live_state, run_service, steam_manager
from modules.errors import UserError
from modules.run_model import (
    add_collectible, new_attempt, new_run, nightmare_request, progress, steam_checklist, update_field,
)
from modules.timer_manager import read_remaining

bp = Blueprint("runs", __name__)


def run_view(filename: str | None) -> dict | None:
    data = game_manager.load_game(filename)
    if data is None:
        return None
    return {"file": filename, "data": data, "deaths": deaths.get(filename), "progress": progress(data)}


@bp.get("/api/state")
def api_state():
    """Tout ce que le dashboard affiche en direct, en une seule requête : il
    l'appelle en boucle pour suivre ce qui se passe dans le chat."""
    current = live_state.current_file()
    return jsonify({
        "now": chrono.now_ms(),
        "live": {
            "current": current,
            "unknown_category": live_state.unknown_category(),
            "nightmare": nightmare_request(game_manager.load_game(current)),
            "bot": bot_process.status(),
        },
        "run": run_view(request.args.get("run") or current),
        "timer": read_remaining(),
        "career": career_manager.get_career(),
        "roadmap": career_manager.get_roadmap(),
        "legacy": career_manager.get_legacy(),
    })


@bp.get("/api/games")
def api_games():
    """Version résumée de chaque run, pour la page Jeux."""
    counts, current = deaths.all(), live_state.current_file()
    mapping = set(game_manager.load_mapping().values())
    return jsonify([{
        "file": f,
        "game": d["game"],
        "cover": d["cover"],
        "steam_appid": d.get("steam_appid"),
        "run": {k: d["run"][k] for k in ("type", "name", "status", "created", "finished")},
        "modules": d["modules"],
        "progress": progress(d),
        "steps": [s["type"] for s in d["steps"]],
        "current_step": d["current_step"],
        "deaths": counts.get(f, 0),
        "best": d["chrono"]["best"]["total"] if d["chrono"]["best"] else None,
        "attempts": d["attempts"]["count"],
        "live": f == current,
        "active": f in mapping,
    } for f, d in game_manager.list_games().items()])


@bp.post("/api/games")
def api_create():
    p = body()
    game, warning = p.get("game"), None
    # Jeu déjà connu sous ce nom de catégorie : on garde son nom d'affichage,
    # pour ranger le nouveau run avec les autres.
    known = game_manager.load_game(game_manager.load_mapping().get(game)) if isinstance(game, str) else None
    source = game_manager.load_game(p["copy_from"]) if p.get("copy_from") else None
    relative = source or known
    appid = p.get("steam_appid") or (relative or {}).get("steam_appid")

    data = new_run(
        known["game"] if known else game, p.get("run_type"), name=p.get("name") or "", modules=p.get("modules"),
        steps=source["steps"] if source else p.get("steps"), collectibles=p.get("collectibles"),
        cover=p.get("cover") or (relative or {}).get("cover"), steam_appid=appid,
    )
    if source:
        data["collectibles"] = {k: {**c, "current": 0} for k, c in source["collectibles"].items()}
    if appid and data["modules"]["checklist"] and _steam_ready():
        try:
            items = steam_manager.get_game_achievements(config.get("STEAM_API_KEY"), config.get("STEAM_ID"), appid)
            if items:
                data["checklist"]["steam"] = steam_checklist(items)
        except steam_manager.SteamAPIError as e:
            warning = f"Run créé, mais sans les succès Steam. {e}"

    filename = game_manager.create_game(data)
    # Le nom d'une fiche supprimée peut resservir : ne pas hériter de ses morts.
    deaths.reset(filename)
    if p.get("live"):
        _go_live(filename)
    elif not known:
        game_manager.activate(filename)
    return jsonify({"file": filename, "warning": warning}), 201


def _go_live(filename: str | None):
    live_state.set_current(filename)
    deaths.refresh_display()


@bp.post("/api/live")
def api_live():
    _go_live(body().get("file"))
    return jsonify({"ok": True})


@bp.post("/api/live/category")
def api_link_category():
    """Associe le jeu affiché sur Twitch à un run qui existe déjà (nom écrit
    différemment sur Twitch, par exemple)."""
    category, filename = live_state.unknown_category(), body().get("file")
    if not category or game_manager.load_game(filename) is None:
        raise UserError("Rien à associer.")
    game_manager.link_category(category, filename)
    _go_live(filename)
    return jsonify({"ok": True})


@bp.post("/api/game/<filename>/update")
def api_update(filename):
    p = body()
    with game_manager.edit_game(filename) as data:
        value = update_field(data, p.get("field"), p.get("value"))
    return jsonify({"value": value, "run": run_view(filename)})


@bp.post("/api/game/<filename>/counter")
def api_add_counter(filename):
    p = body()
    with game_manager.edit_game(filename) as data:
        add_collectible(data, p.get("label"), p.get("total"), p.get("icon") or "")
        data["modules"]["collectibles"] = True
    return jsonify({"run": run_view(filename)})


@bp.post("/api/game/<filename>/chrono")
def api_chrono(filename):
    now = chrono.now_ms()  # avant d'attendre le verrou, pour ne pas fausser le temps
    action = body().get("action")
    with game_manager.edit_game(filename) as data:
        chrono.apply(data, action, now)
    return jsonify({"run": run_view(filename), "now": chrono.now_ms()})


@bp.post("/api/game/<filename>/attempt")
def api_attempt(filename):
    body()
    with game_manager.edit_game(filename) as data:
        if not data["modules"]["attempts"] or data["modules"]["chrono"]:
            raise UserError("Les essais se comptent avec le chrono sur ce run.")
        new_attempt(data)
    return jsonify({"run": run_view(filename)})


@bp.post("/api/game/<filename>/death")
def api_death(filename):
    if game_manager.load_game(filename) is None:
        raise UserError("Run introuvable.", 404)
    actions = {"increment": deaths.increment, "decrement": deaths.decrement, "reset": deaths.reset}
    action = body().get("action")
    if action not in actions:
        raise UserError("Action inconnue.")
    actions[action](filename)
    return jsonify({"run": run_view(filename)})


@bp.post("/api/game/<filename>/finish")
def api_finish(filename):
    p = body()
    entry = run_service.finish_run(
        filename, p["deaths"] if p.get("deaths") is not None else deaths.get(filename),
        completion=p.get("completion") or "", sessions=p.get("sessions"), started=p.get("started") or "",
    )
    return jsonify({"legacy": entry, "run": run_view(filename)})


@bp.post("/api/game/<filename>/reset")
def api_reset(filename):
    p = body()
    game_manager.reset_game(filename, achievements=bool(p.get("achievements")), record=bool(p.get("record")))
    deaths.reset(filename)
    return jsonify({"run": run_view(filename)})


@bp.delete("/api/game/<filename>")
def api_delete(filename):
    was_live = live_state.current_file() == filename
    game_manager.delete_game(filename)
    if was_live:
        _go_live(None)
    return jsonify({"ok": True})


# ── Steam ────────────────────────────────────────────────────────────────────

def _steam_ready() -> bool:
    return bool(config.get("STEAM_API_KEY") and config.get("STEAM_ID"))


@bp.get("/api/steam/library")
def api_steam_library():
    if not _steam_ready():
        raise UserError("Ajoute ta clé Steam dans Paramètres pour voir ta bibliothèque.")
    return jsonify(steam_manager.get_owned_games(config.get("STEAM_API_KEY"), config.get("STEAM_ID")))


@bp.post("/api/game/<filename>/steam")
def api_steam_refresh(filename):
    """Recharge les succès. L'appel à Steam se fait hors du verrou : il peut
    durer 20 secondes, pendant lesquelles le bot doit pouvoir écrire."""
    body()
    data = game_manager.load_game(filename)
    if data is None:
        raise UserError("Run introuvable.", 404)
    if not data.get("steam_appid"):
        raise UserError("Ce jeu n'est pas relié à Steam.")
    if not _steam_ready():
        raise UserError("Ajoute ta clé Steam dans Paramètres.")
    items = steam_manager.get_game_achievements(config.get("STEAM_API_KEY"), config.get("STEAM_ID"), data["steam_appid"])
    if not items:
        raise UserError("Ce jeu n'a pas de succès Steam.", 404)
    with game_manager.edit_game(filename) as data:
        data["checklist"]["steam"] = steam_checklist(items)
        data["modules"]["checklist"] = True
    return jsonify({"run": run_view(filename)})
