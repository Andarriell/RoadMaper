"""
Messages envoyés dans le chat. Tous s'adaptent aux modules activés sur le run :
rien n'est écrit pour un jeu en particulier.
"""

from modules.chrono import elapsed, format_ms, now_ms
from modules.run_model import normalize

TWITCH_LIMIT = 500


def split_message(text: str, limit: int = TWITCH_LIMIT, maximum: int = 3) -> list[str]:
    """Découpe un message trop long pour Twitch, de préférence entre deux
    informations séparées par « | »."""
    messages, current = [], ""
    for part in text.split(" | "):
        while len(part) > limit:
            head, part = part[:limit - 1] + "…", part[limit - 1:]
            if current:
                messages.append(current)
                current = ""
            messages.append(head)
        candidate = f"{current} | {part}" if current else part
        if len(candidate) > limit:
            messages.append(current)
            candidate = part
        current = candidate
    messages.append(current)
    if len(messages) > maximum:
        messages = messages[:maximum]
        messages[-1] = messages[-1][:limit - 4] + " | …"
    return messages


def compute_step_progress(data: dict) -> dict:
    """État d'avancement dans les étapes."""
    steps, index = data.get("steps", []), data.get("current_step", 0)
    total = len(steps)
    pct = round(index / total * 100) if total else 0
    if index >= total:
        return {"finished": True, "progress": pct}
    step = steps[index]
    return {
        "finished": False,
        "progress": pct,
        "step_type": step.get("type", "story"),
        "step_name": step.get("name", "?"),
        "boss_name": step.get("boss") or step.get("name", "?"),
    }


def compute_steam_progress(data: dict, key: str = "steam") -> dict:
    """done/total sont recalculés depuis la liste plutôt que stockés, pour ne
    jamais se désynchroniser des cases cochées."""
    items = data.get("checklist", {}).get(key, {}).get("items", [])
    total = len(items)
    done = sum(1 for i in items if i.get("done"))
    return {"done": done, "total": total, "pct": round(done / total * 100) if total else 0}


def format_objectifs(objectifs: list) -> str:
    if not objectifs:
        return "aucun objectif défini"
    done = sum(1 for o in objectifs if o.get("done"))
    if done >= len(objectifs):
        return f"{done}/{len(objectifs)} ✅ tous validés"
    following = next(o.get("name", "?") for o in objectifs if not o.get("done"))
    return f"{done}/{len(objectifs)}, prochain : {following}"


def format_step(data: dict) -> str:
    info = compute_step_progress(data)
    if not data.get("steps"):
        return "📍 Aucune étape définie"
    if info["finished"]:
        return "🏁 Parcours terminé"
    if info["step_type"] == "boss":
        boss = info["boss_name"]
        where = f" ({info['step_name']})" if info["step_name"] != boss else ""
        return f"👹 Boss : {boss}{where} | 📊 {info['progress']} %"
    if info["step_type"] == "ending":
        return f"🏁 Fin du jeu : {info['step_name']}"
    return f"📍 {info['step_name']} | 📊 {info['progress']} %"


def format_counters(data: dict) -> str:
    parts = []
    for key, c in data.get("collectibles", {}).items():
        following = f" (prochain : {c['current_name']})" if c.get("current_name") else ""
        parts.append(f"{c.get('icon', '')} {c.get('label', key)} : {c.get('current', 0)}/{c.get('total', 0)}{following}".strip())
    return " | ".join(parts)


def format_chrono(data: dict, now: int | None = None) -> str:
    c = data["chrono"]
    now = now_ms() if now is None else now
    best = f" | 🥇 Record : {format_ms(c['best']['total'])}" if c["best"] else ""
    if c["state"] == "idle":
        return f"⏱️ Chrono arrêté{best}"
    label = {"running": "En cours", "paused": "En pause", "finished": "Terminé en"}[c["state"]]
    return f"⏱️ {label} : {format_ms(elapsed(c, now))}{best}"


def format_run(data: dict | None, death_count: int) -> str:
    if not data:
        return "❌ Aucun run en cours."
    data = normalize(data)
    modules, run = data["modules"], data["run"]
    label = f" ({run['name']})" if run["name"] != "Run" else ""
    parts = [f"🎮 {data['game']}{label}"]
    if run["status"] == "termine":
        parts.append("🏆 Run terminé")
    if modules["chrono"]:
        parts.append(format_chrono(data))
    if modules["steps"] and data["steps"]:
        parts.append(format_step(data))
    if modules["death"]:
        parts.append(f"💀 Morts : {death_count}")
    if modules["attempts"]:
        parts.append(f"🔁 Essai n° {max(1, data['attempts']['count'])}")
    if modules["collectibles"] and data["collectibles"]:
        parts.append(format_counters(data))
    if modules["checklist"]:
        for key, cl in data["checklist"].items():
            p = compute_steam_progress(data, key)
            parts.append(f"{cl.get('icon', '')} {cl.get('label', key)} : {p['done']}/{p['total']} ({p['pct']} %)".strip())
    if data["objectifs"]:
        parts.append(f"🎯 Objectifs : {format_objectifs(data['objectifs'])}")
    return " | ".join(parts)
