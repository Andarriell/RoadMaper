"""
Modèle d'un run : ce que contient un fichier de userdata/games/.

Un fichier = un run. Un même jeu peut en avoir plusieurs (Histoire, puis
speedrun), chacun avec sa progression. Les fonctions de ce module sont pures :
elles ne lisent ni n'écrivent aucun fichier.
"""

import copy
import re
import unicodedata
from datetime import date
from urllib.parse import urlparse

from modules.errors import UserError

DATE_FORMAT = "%d/%m/%Y"

MODULES = {
    "death": "Compteur de morts",
    "steps": "Étapes du parcours",
    "collectibles": "Compteurs (boss, objets…)",
    "checklist": "Succès Steam",
    "chrono": "Chrono et temps par étape",
    "attempts": "Nombre d'essais",
}

# Chaque type n'est qu'un point de départ : les modules restent modifiables
# ensuite, run par run.
RUN_TYPES = {
    "histoire": {
        "label": "Histoire",
        "desc": "Tu avances dans le jeu et le chat suit où tu en es.",
        "modules": ["death", "steps"],
    },
    "cent": {
        "label": "100 %",
        "desc": "Succès, objets à ramasser, boss : tout ce qu'il reste à finir.",
        "modules": ["death", "steps", "collectibles", "checklist"],
    },
    "speedrun": {
        "label": "Speedrun",
        "desc": "Un chrono, un temps par étape, ton record et tes essais.",
        "modules": ["steps", "chrono", "attempts"],
    },
    "defi": {
        "label": "Défi",
        "desc": "Sans mourir, sans dégât, niveau 1… On compte les essais et le plus loin atteint.",
        "modules": ["death", "steps", "attempts"],
    },
    "libre": {
        "label": "Libre",
        "desc": "Tu choisis toi-même ce qui s'affiche.",
        "modules": [],
    },
}

STEP_TYPES = ("story", "boss", "ending")
MAX_ITEMS = 500
_COVER_HOSTS = {
    "static-cdn.jtvnw.net",
    "cdn.cloudflare.steamstatic.com",
    "shared.cloudflare.steamstatic.com",
}


def empty_chrono() -> dict:
    return {"state": "idle", "started_at": 0, "elapsed": 0, "splits": [], "best": None, "golds": [], "undo": None}


def normalize(data: dict) -> dict:
    """Complète un run avec les champs manquants. Les fichiers créés avant
    l'arrivée des types de run restent ainsi utilisables sans conversion."""
    data = copy.deepcopy(data)
    data.setdefault("game", "Jeu sans nom")
    run = data.setdefault("run", {})
    if run.get("type") not in RUN_TYPES:
        run["type"] = "libre"
    run.setdefault("name", RUN_TYPES[run["type"]]["label"] if run["type"] != "libre" else "Run")
    run.setdefault("status", "en_cours")
    run.setdefault("created", None)
    run.setdefault("finished", None)
    run.setdefault("days", [])

    modules = data.setdefault("modules", {})
    data["modules"] = {name: bool(modules.get(name, False)) for name in MODULES}

    for key, default in (("objectifs", []), ("steps", []), ("collectibles", {}), ("checklist", {})):
        if not isinstance(data.get(key), type(default)):
            data[key] = default
    ids = [s.get("id") for s in data["steps"]]
    if not all(_is_int(i) for i in ids) or len(set(ids)) < len(ids):
        for i, s in enumerate(data["steps"], 1):
            s["id"] = i
    step = data.get("current_step")
    data["current_step"] = clamp(step, 0, len(data["steps"])) if _is_int(step) else 0
    data["chrono"] = {**empty_chrono(), **(data.get("chrono") or {})}
    data["attempts"] = {"count": 0, "best_step": 0, **(data.get("attempts") or {})}
    data["nightmare"] = {"active": False, "by": None, **(data.get("nightmare") or {})}
    if not data.get("cover"):
        appid = data.get("steam_appid")
        data["cover"] = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/library_600x900.jpg" if appid else None
    return data


def new_run(game: str, run_type: str, *, name: str = "", modules=None, steps=None,
            collectibles=None, cover=None, steam_appid=None, checklist_items=None) -> dict:
    game = _text(game, "Le nom du jeu", 100)
    if not isinstance(run_type, str) or run_type not in RUN_TYPES:
        raise UserError("Type de run inconnu.")
    active = RUN_TYPES[run_type]["modules"] if modules is None else modules
    if not isinstance(active, list) or any(m not in MODULES for m in active):
        raise UserError("Liste de modules invalide.")
    data = {
        "game": game,
        "run": {
            "type": run_type,
            "name": _text(name or RUN_TYPES[run_type]["label"], "Le nom du run", 60),
            "status": "en_cours",
            "created": date.today().strftime(DATE_FORMAT),
        },
        "cover": clean_cover(cover),
        "objectifs": [],
        "modules": {m: m in active for m in MODULES},
        "current_step": 0,
        "steps": clean_steps(steps or []),
        "collectibles": {},
        "checklist": {},
    }
    for c in collectibles or []:
        add_collectible(data, c.get("label"), c.get("total"), c.get("icon", ""), key=c.get("key"))
    if steam_appid is not None:
        data["steam_appid"] = check_appid(steam_appid)
    if checklist_items:
        data["checklist"]["steam"] = steam_checklist(checklist_items)
    return normalize(data)


def check_appid(value) -> int:
    if not _is_int(value) or value <= 0:
        raise UserError("Identifiant Steam invalide.")
    return value


def steam_checklist(items: list[dict]) -> dict:
    return {"label": "Succès Steam", "icon": "🏆", "items": items}


def add_collectible(data: dict, label, total, icon="", key=None) -> str:
    """Ajoute un compteur et renvoie sa clé. La clé vient du libellé, pour que
    « Boss » réponde à !boss et !add boss dans le chat. ``key`` : celle d'une fiche
    partagée, qui peut différer du libellé ; une clé mal formée est ignorée."""
    label = _text(label, "Le nom du compteur", 40)
    if not _is_int(total) or not 1 <= total <= 9999:
        raise UserError("Le total du compteur doit être un nombre entre 1 et 9999.")
    if not isinstance(key, str) or key != slugify(key):
        key = None
    key = key or slugify(label)
    if not key:
        raise UserError("Le nom du compteur doit contenir au moins une lettre ou un chiffre.")
    if key in data["collectibles"]:
        raise UserError(f"Il y a déjà un compteur « {label} ».")
    data["collectibles"][key] = {"label": label, "icon": _text(icon, "L'icône", 8, required=False), "current": 0, "total": total}
    return key


def slugify(text: str) -> str:
    text = text.lower().replace("œ", "oe").replace("æ", "ae")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")[:40]


def clean_steps(value, known=()) -> list[dict]:
    """``known`` : identifiants des étapes déjà dans le run. Une étape garde le
    sien quand on la renomme ou la déplace ; toute autre en reçoit un nouveau."""
    if not isinstance(value, list) or len(value) > MAX_ITEMS:
        raise UserError("Liste d'étapes invalide.")
    steps, free, last_id = [], set(known), max(known, default=0)
    for s in value:
        if not isinstance(s, dict):
            raise UserError("Liste d'étapes invalide.")
        kind = s.get("type", "story")
        if not isinstance(kind, str) or kind not in STEP_TYPES:
            raise UserError("Type d'étape inconnu.")
        step_id = s.get("id")
        if _is_int(step_id) and step_id in free:
            free.remove(step_id)
        else:
            step_id = last_id = last_id + 1
        step = {
            "id": step_id,
            "name": _text(s.get("name"), "Le nom de l'étape", 100),
            "type": kind,
            "description": _text(s.get("description", ""), "La description", 300, required=False),
        }
        if kind == "boss":
            step["boss"] = _text(s.get("boss") or step["name"], "Le nom du boss", 100)
        steps.append(step)
    return steps


def next_is_open(data: dict) -> bool:
    """Rien n'est prévu après l'étape en cours, sauf peut-être la fin du jeu. Même
    règle que le bloc « Où vas-tu ensuite ? » de la page En direct."""
    steps, i = data["steps"], data["current_step"]
    if steps and steps[-1]["type"] == "ending":
        return i + 1 < len(steps) and steps[i + 1]["type"] == "ending"
    return i >= len(steps) - 1


def go_to_new_step(data: dict, name, kind="story"):
    """Construire le parcours en jouant : ajoute l'étape où le streamer arrive,
    juste après celle en cours, et y passe. Une « Fin » déjà posée reste au bout."""
    if data["modules"]["chrono"]:
        raise UserError("Sur un speedrun, prépare les étapes avant de lancer le chrono.")
    place = min(data["current_step"] + 1, len(data["steps"]))
    steps = [*data["steps"][:place], {"name": name, "type": kind}, *data["steps"][place:]]
    _replace_steps(data, clean_steps(steps, known=[s["id"] for s in data["steps"]]))
    data["current_step"] = place
    data["modules"]["steps"] = True


def _replace_steps(data: dict, steps: list[dict]):
    """Installe un nouveau parcours sans perdre la place du streamer : l'étape
    en cours et la plus lointaine atteinte suivent leur étape, pas leur numéro."""
    before, after = [s["id"] for s in data["steps"]], [s["id"] for s in steps]
    data["steps"] = steps
    data["current_step"] = _follow(data["current_step"], before, after)
    data["attempts"]["best_step"] = _follow(data["attempts"]["best_step"], before, after)
    if after[:len(before)] != before:
        # Les temps sont rangés par numéro d'étape : ils ne correspondent plus.
        # Renommer ou ajouter à la fin ne décale rien, et le record global
        # reste valable dans tous les cas.
        data["chrono"].update(golds=[], splits=[], state="idle", elapsed=0, undo=None)
        if data["chrono"]["best"]:
            data["chrono"]["best"]["splits"] = []


def _follow(position: int, before: list[int], after: list[int]) -> int:
    """Nouvelle position d'une étape. Si elle a été supprimée, c'est la suivante
    encore présente ; s'il n'y en a pas, tout ce qui restait a été franchi."""
    if position == 0:
        return 0  # run pas commencé : une étape ajoutée en tête n'est pas déjà franchie
    places = {step_id: i for i, step_id in enumerate(after)}
    ahead = [places[step_id] for step_id in before[position:] if step_id in places]
    if ahead:
        return ahead[0]
    return max((places[step_id] for step_id in before if step_id in places), default=-1) + 1


def clean_items(value) -> list[dict]:
    """Objectifs ou succès : {name, desc, done}."""
    if not isinstance(value, list) or len(value) > MAX_ITEMS:
        raise UserError("Liste invalide.")
    items = []
    for it in value:
        if not isinstance(it, dict):
            raise UserError("Liste invalide.")
        items.append({
            "name": _text(it.get("name"), "Le nom", 200),
            "desc": _text(it.get("desc", ""), "La description", 500, required=False),
            "done": bool(it.get("done")),
        })
    return items


def clean_cover(value) -> str | None:
    """Jaquette : uniquement les serveurs d'images de Twitch et de Steam, pour
    qu'une fiche partagée ne puisse pas faire charger une adresse arbitraire."""
    if not value:
        return None
    url = urlparse(value) if isinstance(value, str) and len(value) < 300 else None
    if not url or url.scheme != "https" or url.hostname not in _COVER_HOSTS:
        raise UserError("Adresse de jaquette non autorisée.")
    return value


def update_field(data: dict, field: str, value):
    """Applique une modification venue du dashboard et renvoie la valeur
    réellement enregistrée. Seuls les champs listés ici sont modifiables :
    une valeur du mauvais type rendrait le run illisible pour le bot."""
    parts = field.split(".") if isinstance(field, str) else []
    match parts:
        case ["current_step"]:
            if _chrono_on(data):
                raise UserError("Le chrono tourne : c'est lui qui fait avancer les étapes.")
            data["current_step"] = clamp(_int(value), 0, len(data["steps"]))
            return data["current_step"]
        case ["steps"]:
            if _chrono_on(data):
                raise UserError("Remets le chrono à zéro avant de modifier les étapes.")
            _replace_steps(data, clean_steps(value, known=[s["id"] for s in data["steps"]]))
            return data["steps"]
        case ["objectifs"]:
            data["objectifs"] = clean_items(value)
            return data["objectifs"]
        case ["objectifs", index, "done"]:
            return _set_done(data["objectifs"], index, value)
        case ["checklist", key, "items", index, "done"] if key in data["checklist"]:
            return _set_done(data["checklist"][key].get("items", []), index, value)
        case ["collectibles", key] if key in data["collectibles"] and value is None:
            del data["collectibles"][key]
            return None
        case ["collectibles", key, "current"] if key in data["collectibles"]:
            c = data["collectibles"][key]
            c["current"] = clamp(_int(value), 0, c.get("total", 0))
            return c["current"]
        case ["collectibles", key, "total"] if key in data["collectibles"]:
            c = data["collectibles"][key]
            c["total"] = clamp(_int(value), 1, 9999)
            c["current"] = min(c.get("current", 0), c["total"])
            return c["total"]
        case ["collectibles", key, "current_name"] if key in data["collectibles"]:
            data["collectibles"][key]["current_name"] = _text(value, "Le nom", 100, required=False)
            return data["collectibles"][key]["current_name"]
        case ["modules", name] if name in MODULES:
            data["modules"][name] = bool(value)
            return data["modules"][name]
        case ["run", "name"]:
            data["run"]["name"] = _text(value, "Le nom du run", 60)
            return data["run"]["name"]
        case ["run", "type"]:
            if not isinstance(value, str) or value not in RUN_TYPES:
                raise UserError("Type de run inconnu.")
            data["run"]["type"] = value
            return value
        case ["run", "status"]:
            if value not in ("en_cours", "termine"):
                raise UserError("Statut inconnu.")
            data["run"]["status"] = value
            return value
        case ["nightmare"]:
            # Refuser ou retirer efface la demande : le chat peut en refaire une.
            data["nightmare"] = {"active": True, "by": data["nightmare"]["by"]} if value else {"active": False, "by": None}
            return data["nightmare"]
        case ["cover"]:
            data["cover"] = clean_cover(value)
            return data["cover"]
    raise UserError("Ce champ n'est pas modifiable.")


# ── Nightmare : la difficulté la plus dure, réclamée par le chat ─────────────
# Le streamer change la difficulté lui-même dans le jeu : une demande attend
# donc sa confirmation, puis le mode reste actif jusqu'à la fin du run.

def request_nightmare(data: dict, who: str) -> bool:
    """Enregistre la demande d'un viewer. Renvoie False si elle n'apporte rien :
    mode déjà actif, ou demande précédente encore en attente."""
    if data["run"]["status"] != "en_cours":
        raise UserError("Ce run est terminé.")
    if data["nightmare"]["active"] or data["nightmare"]["by"]:
        return False
    data["nightmare"]["by"] = who
    return True


def nightmare_request(data: dict | None) -> str | None:
    """Auteur de la demande qui attend une réponse du streamer."""
    if data is None or data["run"]["status"] != "en_cours" or data["nightmare"]["active"]:
        return None
    return data["nightmare"]["by"]


def nightmare_on(data: dict) -> bool:
    return data["nightmare"]["active"] and data["run"]["status"] == "en_cours"


def reset_run(data: dict, *, achievements: bool = False, record: bool = False):
    """Ramène la progression au départ, sans toucher à ce que le streamer a
    préparé : étapes, compteurs, objectifs, jaquette, affichage. Les succès et le
    record restent, sauf demande : les uns viennent de Steam, l'autre ne se
    retrouve pas."""
    data["run"].update(status="en_cours", created=date.today().strftime(DATE_FORMAT), finished=None, days=[])
    data["current_step"] = 0
    for counter in data["collectibles"].values():
        counter["current"] = 0
        counter.pop("current_name", None)
    for item in data["objectifs"]:
        item["done"] = False
    if achievements:
        for checklist in data["checklist"].values():
            for item in checklist.get("items", []):
                item["done"] = False
    data["attempts"] = {"count": 0, "best_step": 0}
    data["nightmare"] = {"active": False, "by": None}
    kept = {} if record else {key: data["chrono"][key] for key in ("best", "golds")}
    data["chrono"] = {**empty_chrono(), **kept}


def new_attempt(data: dict):
    """Repart du début en gardant la meilleure progression atteinte."""
    a = data["attempts"]
    a["best_step"] = max(a["best_step"], data["current_step"])
    a["count"] += 1
    data["current_step"] = 0


def progress(data: dict) -> dict:
    """Avancement global, du critère le plus parlant au moins précis."""
    items = [i for cl in data["checklist"].values() for i in cl.get("items", [])] if data["modules"]["checklist"] else []
    if data["modules"]["steps"] and data["steps"]:
        done, total, unit = data["current_step"], len(data["steps"]), "étapes"
    elif items:
        done, total, unit = sum(1 for i in items if i.get("done")), len(items), "succès"
    elif data["modules"]["collectibles"] and data["collectibles"]:
        done = sum(c.get("current", 0) for c in data["collectibles"].values())
        total = sum(c.get("total", 0) for c in data["collectibles"].values())
        unit = "objets"
    else:
        done, total, unit = sum(1 for o in data["objectifs"] if o.get("done")), len(data["objectifs"]), "objectifs"
    return {"done": done, "total": total, "unit": unit, "pct": round(done / total * 100) if total else 0}


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(value, high))


def _chrono_on(data: dict) -> bool:
    """Un chrono désactivé en pleine course ne compte pas : plus aucun bouton ne
    permettrait de l'arrêter."""
    return data["modules"]["chrono"] and data["chrono"]["state"] in ("running", "paused")


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _int(value) -> int:
    if not _is_int(value):
        raise UserError("Il faut un nombre entier.")
    return value


def _text(value, what: str, limit: int, required: bool = True) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise UserError(f"{what} doit être du texte.")
    value = " ".join(value.split())
    if required and not value:
        raise UserError(f"{what} est vide.")
    if len(value) > limit:
        raise UserError(f"{what} dépasse {limit} caractères.")
    return value


def _set_done(items: list, index: str, value) -> bool:
    if not index.isdigit() or int(index) >= len(items):
        raise UserError("Cette ligne n'existe plus, recharge la page.", 404)
    items[int(index)]["done"] = bool(value)
    return bool(value)
