"""Opérations qui touchent plusieurs fichiers, communes au bot et au dashboard."""

from datetime import date

from modules import career_manager, game_manager
from modules.errors import UserError
from modules.run_model import DATE_FORMAT


def finish_run(filename: str, deaths: int, *, completion: str = "", sessions: int | None = None,
               started: str = "") -> dict:
    """Clôt un run : il passe en « terminé », rejoint l'historique de la chaîne
    et met à jour les stats. Ce qui n'est pas précisé est déduit du run."""
    if started and not career_manager.is_valid_date(started):
        raise UserError("Date invalide, format attendu : JJ/MM/AAAA (ex : 01/07/2026).")
    if sessions is not None and (not isinstance(sessions, int) or not 0 <= sessions <= 10_000):
        raise UserError("Le nombre de sessions doit être un entier positif.")
    if not isinstance(deaths, int) or not 0 <= deaths <= 1_000_000:
        raise UserError("Le nombre de morts doit être un entier positif.")
    if not isinstance(completion, str) or len(completion) > 60:
        raise UserError("Le nom du run est trop long.")

    today = date.today().strftime(DATE_FORMAT)
    with game_manager.edit_game(filename) as data:
        run = data["run"]
        if run["status"] == "termine":
            raise UserError("Ce run est déjà terminé.")
        if data["chrono"]["state"] in ("running", "paused"):
            raise UserError("Le chrono tourne encore : termine ou remets-le à zéro d'abord.")
        run.update(status="termine", finished=today)
        summary = {
            "game_name": data["game"],
            "completion": completion.strip() or run["name"],
            "deaths": deaths,
            "sessions": sessions if sessions is not None else max(1, len(run["days"])),
            "started_on": started or run["created"] or (run["days"][0] if run["days"] else today),
            "time_ms": data["chrono"]["best"]["total"] if data["modules"]["chrono"] and data["chrono"]["best"] else None,
            "attempts": data["attempts"]["count"] if data["modules"]["attempts"] else None,
        }
        is_100 = run["type"] == "cent" or summary["completion"].replace(" ", "") == "100%"

    entry = career_manager.add_run(**summary)
    career_manager.record_finished_run(deaths, is_100)
    return entry
