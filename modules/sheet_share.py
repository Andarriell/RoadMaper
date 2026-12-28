"""
Partager une fiche avec un autre streamer : son parcours, ses compteurs et ses
objectifs, jamais la progression, les morts, les temps ni les dates.

Un fichier reçu vient de quelqu'un d'autre : il est reconstruit avec les mêmes
vérifications qu'une fiche créée à la main, et tout champ inconnu est ignoré.
"""

from modules.errors import UserError
from modules.run_model import MODULES, clean_items, new_run

FORMAT = "roadmaper_fiche"


def export_sheet(data: dict) -> dict:
    return {FORMAT: {
        "game": data["game"],
        "type": data["run"]["type"],
        "name": data["run"]["name"],
        "modules": [m for m, on in data["modules"].items() if on],
        "steps": [{k: s[k] for k in ("name", "type", "description", "boss") if s.get(k)} for s in data["steps"]],
        "collectibles": [{"key": key, "label": c["label"], "icon": c.get("icon", ""), "total": c["total"]}
                         for key, c in data["collectibles"].items()],
        "objectifs": [{"name": o["name"], "desc": o.get("desc", "")} for o in data["objectifs"]],
        "cover": data.get("cover"),
        "steam_appid": data.get("steam_appid"),
    }}


def import_sheet(payload: dict) -> dict:
    sheet = payload.get(FORMAT)
    if not isinstance(sheet, dict):
        raise UserError("Ce fichier n'est pas une fiche RoadMaper.")
    counters, modules = sheet.get("collectibles") or [], sheet.get("modules") or []
    if not isinstance(counters, list) or len(counters) > 100 or not all(isinstance(c, dict) for c in counters):
        raise UserError("Les compteurs de cette fiche sont illisibles.")
    if not isinstance(modules, list):
        raise UserError("Cette fiche est illisible.")
    goals = clean_items(sheet.get("objectifs") or [])
    data = new_run(
        sheet.get("game"), sheet.get("type"), name=sheet.get("name") or "",
        # Une version plus récente peut avoir d'autres modules : on garde ceux qu'on connaît.
        modules=[m for m in modules if isinstance(m, str) and m in MODULES],
        steps=sheet.get("steps"), collectibles=counters, cover=sheet.get("cover"), steam_appid=sheet.get("steam_appid"),
    )
    data["objectifs"] = [{**g, "done": False} for g in goals]
    return data
