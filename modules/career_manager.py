"""
Le parcours de la chaîne : stats globales (career.json), runs terminés
(legacy.json) et jeux prévus (roadmap.json).
"""

from datetime import datetime

from modules.chrono import format_ms
from modules.errors import UserError
from modules.file_lock import FileLock
from modules.paths import CAREER_FILE, LEGACY_FILE, ROADMAP_FILE
from modules.run_model import DATE_FORMAT
from modules.storage import read_json, write_json

_COUNTERS = ("games_finished", "games_100", "bosses_defeated", "total_deaths", "stream_hours")
ROADMAP_STATUSES = {"termine": "✅", "en_cours": "🎮", "prevu": "⬜"}


def career_lock() -> FileLock:
    return FileLock(CAREER_FILE)


def legacy_lock() -> FileLock:
    return FileLock(LEGACY_FILE)


def roadmap_lock() -> FileLock:
    return FileLock(ROADMAP_FILE)


# ── Carrière ──────────────────────────────────────────────────────────────────

def get_career() -> dict:
    """Toujours complet, y compris sur une installation neuve sans fichier."""
    return {"started": "", **dict.fromkeys(_COUNTERS, 0), "current_project": "", **(read_json(CAREER_FILE, {}) or {})}


def update_career(field: str, value):
    if field in _COUNTERS:
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 10_000_000:
            raise UserError("Il faut un nombre entier positif.")
    elif field in ("started", "current_project"):
        if not isinstance(value, str) or len(value) > 100:
            raise UserError("Texte trop long (100 caractères maximum).")
        value = " ".join(value.split())
    else:
        raise UserError("Ce champ n'est pas modifiable.")
    with career_lock():
        career = get_career()
        career[field] = value
        write_json(CAREER_FILE, career)
    return value


def record_finished_run(deaths: int, completed_100: bool):
    with career_lock():
        career = get_career()
        career["games_finished"] += 1
        career["games_100"] += 1 if completed_100 else 0
        career["total_deaths"] += deaths
        write_json(CAREER_FILE, career)


def format_carriere(career: dict, channel: str) -> str:
    parts = [f"🏆 {channel}"]
    if career.get("started"):
        parts.append(f"En stream depuis {career['started']}")
    parts += [
        f"🎮 Jeux terminés : {career['games_finished']}",
        f"💯 100 % : {career['games_100']}",
        f"👹 Boss vaincus : {career['bosses_defeated']}",
        f"💀 Morts : {career['total_deaths']}",
    ]
    if career.get("stream_hours"):
        parts.append(f"⏱️ {career['stream_hours']} h de stream")
    if career.get("current_project"):
        parts.append(f"🔥 En ce moment : {career['current_project']}")
    return " | ".join(parts)


# ── Runs terminés ─────────────────────────────────────────────────────────────

def is_valid_date(date_str, fmt: str = DATE_FORMAT) -> bool:
    if not isinstance(date_str, str):
        return False
    try:
        datetime.strptime(date_str, fmt)
        return True
    except ValueError:
        return False


def get_legacy() -> dict:
    data = read_json(LEGACY_FILE, {}) or {}
    data.setdefault("runs", [])
    return data


def add_run(game_name: str, completion: str, deaths: int, sessions: int, started_on: str,
            time_ms: int | None = None, attempts: int | None = None) -> dict:
    run = {
        "game": game_name,
        "completion": completion,
        "finished": datetime.now().strftime(DATE_FORMAT),
        "started": started_on,
        "deaths": deaths,
        "sessions": sessions,
    }
    if time_ms is not None:
        run["time_ms"] = time_ms
    if attempts:
        run["attempts"] = attempts
    with legacy_lock():
        legacy = get_legacy()
        legacy["runs"].append(run)
        write_json(LEGACY_FILE, legacy)
    return run


def format_legacy(legacy: dict, channel: str, limit: int = 3) -> str:
    runs = legacy.get("runs", [])
    if not runs:
        return "📜 Aucun run terminé pour l'instant, le palmarès se construit stream après stream !"
    parts = [f"📜 Runs terminés de {channel}"]
    for r in runs[-limit:][::-1]:
        details = [f"🏆 {r['game']} ({r['completion']})"]
        if r.get("time_ms") is not None:
            details.append(f"⏱️ {format_ms(r['time_ms'])}")
        details += [f"💀 {r['deaths']}", f"terminé le {r['finished']}"]
        parts.append(", ".join(details))
    if len(runs) > limit:
        parts.append(f"et {len(runs) - limit} autre(s)")
    return " | ".join(parts)


# ── Jeux prévus ───────────────────────────────────────────────────────────────

def get_roadmap() -> dict:
    data = read_json(ROADMAP_FILE, {}) or {}
    data.setdefault("games", [])
    return data


def save_roadmap(payload) -> dict:
    data = {"games": clean_roadmap(payload)}
    with roadmap_lock():
        write_json(ROADMAP_FILE, data)
    return data


def clean_roadmap(payload) -> list[dict]:
    games = payload.get("games") if isinstance(payload, dict) else None
    if not isinstance(games, list) or len(games) > 200:
        raise UserError("Liste de jeux invalide.")
    cleaned = []
    for g in games:
        name = g.get("name") if isinstance(g, dict) else None
        if not isinstance(name, str) or not name.strip() or len(name) > 100:
            raise UserError("Chaque jeu prévu doit avoir un nom (100 caractères maximum).")
        if g.get("status") not in ROADMAP_STATUSES:
            raise UserError(f"Statut inconnu pour « {name} ».")
        kind = g.get("type") or ""
        if not isinstance(kind, str) or len(kind) > 40:
            raise UserError(f"Type trop long pour « {name} ».")
        cleaned.append({"name": name.strip(), "status": g["status"], "type": kind.strip()})
    return cleaned


def format_roadmap(roadmap: dict, channel: str) -> str:
    games = roadmap.get("games", [])
    if not games:
        return "🗺️ Aucun jeu prévu pour l'instant, tout est possible !"
    parts = [f"🗺️ Prévu chez {channel}"]
    for g in games:
        kind = f" ({g['type']})" if g.get("type") else ""
        parts.append(f"{ROADMAP_STATUSES.get(g.get('status'), '⬜')} {g.get('name', '?')}{kind}")
    return " | ".join(parts)
