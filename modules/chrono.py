"""
Chrono de speedrun, avec un temps par étape du parcours.

Le chrono n'est pas un compteur qui tourne : on enregistre l'heure de départ et
on calcule l'écart. Il reste donc juste même si le dashboard, le bot ou le PC
redémarre au milieu d'un run. Toutes les durées sont en millisecondes.
"""

import time
from datetime import date

from modules.errors import UserError
from modules.run_model import DATE_FORMAT, new_attempt


def now_ms() -> int:
    return int(time.time() * 1000)


def elapsed(c: dict, now: int) -> int:
    if c["state"] == "running":
        return max(0, c["elapsed"] + now - c["started_at"])
    if c["state"] == "finished" and c["splits"]:
        return c["splits"][-1]
    return c["elapsed"]


def apply(data: dict, action: str, now: int | None = None):
    """Applique une action au run. Lève UserError si elle n'a pas de sens dans
    l'état actuel (ex. mettre en pause un chrono arrêté)."""
    now = now_ms() if now is None else now
    actions = {"start": _start, "split": _split, "undo": _undo, "pause": _pause, "resume": _resume, "reset": _reset}
    if action not in actions:
        raise UserError("Action de chrono inconnue.")
    if not data["modules"]["chrono"]:
        raise UserError("Le chrono n'est pas activé sur ce run.")
    actions[action](data, data["chrono"], now)


def _start(data, c, now):
    if c["state"] in ("running", "paused"):
        raise UserError("Le chrono est déjà lancé.")
    new_attempt(data)
    c.update(state="running", started_at=now, elapsed=0, splits=[], undo=None)


def _split(data, c, now):
    if c["state"] != "running":
        raise UserError("Lance le chrono avant de passer à l'étape suivante.")
    c["splits"].append(elapsed(c, now))
    total = max(1, len(data["steps"]))
    if data["steps"]:
        data["current_step"] = min(len(c["splits"]), total)
    if len(c["splits"]) >= total:
        c["undo"] = {"best": c["best"], "golds": list(c["golds"])}
        c["state"] = "finished"
        _record(c)


def _record(c):
    """Met à jour le record et le meilleur temps de chaque étape."""
    _record_golds(c)
    total = c["splits"][-1]
    if not c["best"] or total < c["best"]["total"]:
        c["best"] = {"total": total, "splits": list(c["splits"]), "date": date.today().strftime(DATE_FORMAT)}


def _record_golds(c):
    durations = [b - a for a, b in zip([0, *c["splits"]], c["splits"])]
    for i, d in enumerate(durations):
        if i < len(c["golds"]):
            c["golds"][i] = min(c["golds"][i], d)
        else:
            c["golds"].append(d)


def _undo(data, c, now):
    if not c["splits"]:
        raise UserError("Il n'y a aucune étape à annuler.")
    if c["state"] == "finished":
        # Fin déclenchée par erreur : le chrono reprend comme s'il n'avait
        # jamais été arrêté, et le record d'avant est rétabli.
        c["best"], c["golds"] = c["undo"]["best"], c["undo"]["golds"]
        c.update(state="running", undo=None)
    c["splits"].pop()
    if data["steps"]:
        data["current_step"] = len(c["splits"])


def _pause(data, c, now):
    if c["state"] != "running":
        raise UserError("Le chrono ne tourne pas.")
    c.update(elapsed=elapsed(c, now), state="paused")


def _resume(data, c, now):
    if c["state"] != "paused":
        raise UserError("Le chrono n'est pas en pause.")
    c.update(started_at=now, state="running")


def _reset(data, c, now):
    if c["state"] in ("running", "paused"):
        # Run abandonné : les étapes réussies comptent quand même pour les
        # meilleurs temps par étape, et pour la progression la plus lointaine.
        _record_golds(c)
        data["attempts"]["best_step"] = max(data["attempts"]["best_step"], data["current_step"])
    c.update(state="idle", started_at=0, elapsed=0, splits=[], undo=None)
    data["current_step"] = 0


def format_ms(ms: int | None, tenths: bool = False) -> str:
    if ms is None:
        return "—"
    s, rest = divmod(int(ms), 1000)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    text = f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
    return f"{text}.{rest // 100}" if tenths else text
