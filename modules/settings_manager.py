"""
Réglages choisis par le streamer dans l'onglet Paramètres : apparence du
dashboard et de l'overlay, sections affichées, commandes du chat.

Tout passe par clean_settings() avant d'être enregistré : ces valeurs finissent
dans du CSS et dans le chat, et un thème peut venir de quelqu'un d'autre.
"""

import copy
import os
import re

import config
from modules import alerts, hotkeys, media
from modules.errors import UserError
from modules.file_lock import FileLock
from modules.paths import SETTINGS_FILE
from modules.storage import read_json, write_json

# ── Apparence ────────────────────────────────────────────────────────────────

COLOR_NAMES = ("bg", "panel", "text", "accent", "danger", "success")


def _preset(label, colors, title, body, shape, decor):
    return {
        "label": label,
        "colors": dict(zip(COLOR_NAMES, colors)),
        "font_title": title, "font_body": body, "shape": shape, "decor": decor,
    }


DEFAULT_PRESET = "neon"
PRESETS = {
    "neon": _preset("Néon Rift", ("#14063f", "#26107a", "#f4f0ff", "#00eaff", "#ff5cab", "#b4ff39"),
                    "Oxanium", "Exo 2", "rond", "grille"),
    "lune": _preset("Lune de sang", ("#2b0420", "#5a0a30", "#fff0e8", "#ffdca3", "#ff6480", "#8cf0c4"),
                    "Pirata One", "Alegreya", "doux", "lune"),
    "braise": _preset("Feu de camp", ("#2b0c04", "#240903", "#ffefdc", "#ffb01f", "#ff6a4d", "#cbe84f"),
                      "Cinzel", "Alegreya Sans", "droit", "flammes"),
    "abysses": _preset("Abysses", ("#003a68", "#001d3a", "#e8fffb", "#2ff5d8", "#ff7a62", "#d9ff6b"),
                       "Limelight", "Lexend", "doux", "abysses"),
    "foret": _preset("Forêt maudite", ("#06352a", "#021813", "#ecfff2", "#e4ff5c", "#ff7d5c", "#5df2b0"),
                     "Almendra", "Alegreya Sans", "doux", "foret"),
    "or": _preset("Âge d'or", ("#2a1d02", "#120c00", "#fff6dc", "#ffd34a", "#ff6b4f", "#a6ef7a"),
                  "Marcellus", "Barlow", "droit", "or"),
    "cerisiers": _preset("Cerisiers", ("#1c2360", "#141a52", "#fff2f8", "#ff9fcb", "#ff6166", "#9ff0b8"),
                         "Shippori Mincho", "Nunito Sans", "doux", "petales"),
    "hyper": _preset("Hyperespace", ("#07071f", "#141a63", "#f3f6ff", "#ffd21f", "#ff6257", "#4dffa6"),
                     "Jersey 20", "Chakra Petch", "droit", "etoiles"),
}

# Polices proposées. Le streamer peut aussi taper le nom d'une autre police
# Google ou d'une police installée sur son PC.
FONTS = {
    "title": ["Oxanium", "Pirata One", "Cinzel", "Limelight", "Almendra", "Marcellus", "Shippori Mincho", "Jersey 20",
              "Saira Condensed", "Bungee", "Teko", "Bebas Neue", "Rajdhani", "Orbitron", "Press Start 2P", "Creepster",
              "MedievalSharp"],
    "body": ["Exo 2", "Alegreya", "Alegreya Sans", "Lexend", "Barlow", "Nunito Sans", "Chakra Petch",
             "Atkinson Hyperlegible", "Inter", "Rubik", "Sometype Mono"],
}
SHAPES = {"droit": "Angles droits", "doux": "Angles doux", "rond": "Angles ronds"}
# Dessinés dans static/js/decor.js ; leur ambiance fixe est dans static/css/decor.css.
NO_DECOR = "aucun"
DECORS = {
    NO_DECOR: "Fond uni",
    "grille": "Grille néon",
    "lune": "Lune rouge",
    "flammes": "Flammes",
    "abysses": "Fonds marins",
    "foret": "Forêt et lucioles",
    "or": "Poussière d'or",
    "petales": "Pétales",
    "etoiles": "Étoiles",
}

SECTIONS = {
    "deaths": "Compteur de morts",
    "objectifs": "Objectifs",
    "career": "Carrière",
    "roadmap": "Jeux prévus",
    "legacy": "Runs terminés",
}

# ── Commandes du chat ────────────────────────────────────────────────────────
# (description, réservée aux modérateurs, délai par défaut en secondes)
# La clé ne change jamais ; le mot à taper dans le chat est un réglage (« names »).
COMMANDS = {
    "run": ("Où en est le run en cours", False, 10),
    "objectif": ("Les objectifs du run", False, 10),
    "step": ("L'étape en cours", False, 10),
    "boss": ("Le compteur de boss", False, 10),
    "progress": ("Tous les compteurs du run", False, 10),
    "succes": ("Les succès Steam débloqués", False, 10),
    "chrono": ("Le temps du speedrun et le record", False, 5),
    "carriere": ("Les stats de la chaîne", False, 20),
    "legacy": ("Les derniers runs terminés", False, 20),
    "roadmap": ("Les jeux prévus", False, 20),
    # Ni délai ni plafond par défaut : un autre bot (WizeBot…) peut réagir à la même
    # commande, et une demande ignorée ici laisserait son effet partir sans le timer.
    "norage": ("Ajoute du temps au timer", False, 0),
    # Sans délai pour la même raison ; le bot ne répond qu'à une nouvelle demande.
    "nightmare": ("Demande la difficulté la plus dure du jeu", False, 0),
    "commandes": ("La liste des commandes", False, 20),
    "death": ("Compte une mort", True, 0),
    "deathreset": ("Remet les morts du run à zéro", True, 0),
    "timerreset": ("Remet le timer à zéro", True, 0),
    "add": ("Ajoute 1 au compteur nommé après la commande", True, 0),
    "next": ("Passe à l'étape suivante", True, 0),
    "split": ("Valide une étape du speedrun", True, 0),
    "essai": ("Commence un nouvel essai", True, 0),
    "finishrun": ("Enregistre le run comme terminé", True, 0),
}
# Éteintes au départ : les viewers y agissent sur le stream, au streamer de le
# vouloir. Leur mot de départ ne reprend pas la clé, propre à une chaîne.
_OPTIONAL = {"norage": "timer", "nightmare": "difficile", "timerreset": "timerstop"}
MAX_NAMES = 5

# Commandes créées par le streamer : le bot répond un texte.
MAX_CUSTOM = 50
MAX_REPLY = 400

OVERLAY_PARTS = {
    "title": "Jeu et run",
    "route": "Parcours",
    "step": "Étape en cours",
    "chrono": "Chrono",
    "nightmare": "Badge de difficulté",
    "deaths": "Morts",
    "counters": "Compteurs",
    "attempts": "Essais",
    "timer": "Timer",
}
OVERLAY_LAYOUTS = {"bandeau": "Bandeau, en bas de l'écran", "colonne": "Colonne, sur le côté"}

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_COMMAND = re.compile(r"\w{1,25}")
_FONT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 \-]{0,39}$")


def _preset_theme(key: str) -> dict:
    return {"preset": key, **{k: v for k, v in copy.deepcopy(PRESETS[key]).items() if k != "label"}}


def default_settings() -> dict:
    return {
        "channel_name": config.get("TWITCH_CHANNEL") or "Ma chaîne",
        "logo": None,
        "theme": _preset_theme(DEFAULT_PRESET),
        "animations": True,
        "sections": {name: True for name in SECTIONS},
        "chat": {
            "commands": {key: {"enabled": key not in _OPTIONAL, "names": [_OPTIONAL.get(key, key)], "cooldown": cooldown,
                               "removed": False, "alert": None}
                         for key, (_, _, cooldown) in COMMANDS.items()},
            "custom": [],
            "norage": {"minutes": 10, "max_minutes": 0, "label": "timer"},  # 0 : sans plafond
            "nightmare": {"label": "Difficile"},
        },
        "overlay": {
            "layout": "bandeau",
            "parts": {name: name not in ("counters", "attempts", "timer") for name in OVERLAY_PARTS},
            "scale": 100,
            "opacity": 85,
        },
        "hotkeys": dict.fromkeys(hotkeys.ACTIONS, ""),  # aucun : chaque jeu a ses touches
    }


def settings_lock() -> FileLock:
    return FileLock(SETTINGS_FILE)


def load_settings() -> dict:
    """Réglages enregistrés, complétés par les valeurs par défaut : un réglage
    ajouté par une mise à jour apparaît sans rien casser."""
    saved = read_json(SETTINGS_FILE, {}) or {}
    settings = default_settings()
    if _has_fixed_names(saved):
        _merge(settings, _fixed_names())
    _merge(settings, saved)
    if "theme" in saved:
        settings["theme"] = _update_theme(settings["theme"], had_decor="decor" in saved["theme"])
    return settings


def _has_fixed_names(saved: dict) -> bool:
    commands = saved.get("chat", {}).get("commands", {})
    return bool(commands) and not any("names" in command for command in commands.values())


def _fixed_names() -> dict:
    """Commandes d'avant qu'on puisse les renommer. Les viewers les connaissent et un
    autre bot peut y réagir : une mise à jour ne doit ni les changer ni les éteindre."""
    commands = {key: {"enabled": True, "names": [key]} for key in COMMANDS}
    commands["nightmare"]["names"].append("nm")
    return {"chat": {"commands": commands, "norage": {"label": "no rage"}, "nightmare": {"label": "Nightmare"}}}


def _update_theme(theme: dict, had_decor: bool) -> dict:
    """Un thème de la liste suit ses retouches d'une version à l'autre ; retiré de
    la liste, il laisse sa place au thème par défaut. Des couleurs choisies à la
    main, elles, ne changent jamais toutes seules."""
    if theme["preset"] != "perso":
        return _preset_theme(theme["preset"] if theme["preset"] in PRESETS else DEFAULT_PRESET)
    # Enregistré avant les décors : il ne doit pas hériter de celui du thème par défaut.
    return theme if had_decor else {**theme, "decor": NO_DECOR}


def is_untouched() -> bool:
    """Vrai tant que rien n'a été réglé : sert à reconnaître un premier lancement."""
    return not os.path.exists(SETTINGS_FILE)


def _merge(base: dict, extra: dict) -> dict:
    for key, value in extra.items():
        if key not in base:
            continue
        if isinstance(base[key], dict) and isinstance(value, dict):
            _merge(base[key], value)
        else:
            base[key] = value
    return base


def save_settings(payload: dict) -> dict:
    """Valide et enregistre une modification, même partielle."""
    if not isinstance(payload, dict):
        raise UserError("Réglages invalides.")
    with settings_lock():
        settings = clean_settings(_merge(load_settings(), payload))
        write_json(SETTINGS_FILE, settings)
    return settings


def set_logo(filename: str | None):
    with settings_lock():
        settings = load_settings()
        settings["logo"] = filename
        write_json(SETTINGS_FILE, settings)


def clean_settings(s: dict) -> dict:
    name = s["channel_name"]
    if not isinstance(name, str) or not name.strip() or len(name) > 40:
        raise UserError("Le nom de la chaîne doit faire entre 1 et 40 caractères.")
    s["channel_name"] = " ".join(name.split())

    theme = s["theme"]
    if theme["preset"] not in PRESETS and theme["preset"] != "perso":
        raise UserError("Thème inconnu.")
    if theme["preset"] in PRESETS:
        theme = s["theme"] = _preset_theme(theme["preset"])
    for key in COLOR_NAMES:
        if not isinstance(theme["colors"].get(key), str) or not _HEX.match(theme["colors"][key]):
            raise UserError("Une couleur doit s'écrire comme #f4c95d.")
    for key in ("font_title", "font_body"):
        if not isinstance(theme[key], str) or not _FONT.match(theme[key]):
            raise UserError("Nom de police invalide : lettres, chiffres, espaces et tirets seulement.")
    if theme["shape"] not in SHAPES:
        raise UserError("Forme d'angles inconnue.")
    if theme["decor"] not in DECORS:
        raise UserError("Décor inconnu.")
    s["animations"] = bool(s["animations"])

    for group in (s["sections"], s["overlay"]["parts"]):
        for key in group:
            group[key] = bool(group[key])

    chat = s["chat"]
    for command in chat["commands"].values():
        command["removed"] = bool(command["removed"])
        command["enabled"] = bool(command["enabled"]) and not command["removed"]
        _check_int(command["cooldown"], 0, 3600, "Le délai d'une commande")
        command["alert"] = _clean_alert(command["alert"])
    chat["custom"] = _clean_custom(chat["custom"])
    _clean_names(chat["commands"], chat["custom"])
    _check_int(chat["norage"]["minutes"], 1, 120, "Le temps ajouté au timer")
    _check_int(chat["norage"]["max_minutes"], 0, 1440, "Le plafond du timer")
    for key in ("norage", "nightmare"):
        label = chat[key]["label"]
        if not isinstance(label, str) or not label.strip() or len(label) > 30:
            raise UserError("Le texte affiché doit faire entre 1 et 30 caractères.")
        chat[key]["label"] = " ".join(label.split())

    if s["overlay"]["layout"] not in OVERLAY_LAYOUTS:
        raise UserError("Disposition d'overlay inconnue.")
    _check_int(s["overlay"]["scale"], 50, 250, "La taille de l'overlay")
    _check_int(s["overlay"]["opacity"], 0, 100, "L'opacité de l'overlay")
    s["hotkeys"] = hotkeys.clean(s["hotkeys"])
    return s


def _clean_custom(commands) -> list[dict]:
    if not isinstance(commands, list) or not all(isinstance(command, dict) for command in commands):
        raise UserError("Commandes invalides.")
    if len(commands) > MAX_CUSTOM:
        raise UserError(f"Tu peux créer {MAX_CUSTOM} commandes au plus.")
    cleaned = []
    for command in commands:
        reply = command.get("reply")
        reply = " ".join(reply.split()) if isinstance(reply, str) else ""
        alert = _clean_alert(command.get("alert"))
        if not reply and not alert:
            raise UserError("Écris une réponse, ou ajoute une image ou un son.")
        if len(reply) > MAX_REPLY:
            raise UserError(f"La réponse doit faire {MAX_REPLY} caractères au plus.")
        if reply.startswith("/"):
            raise UserError("La réponse ne peut pas commencer par « / » : Twitch y verrait un ordre, pas un message.")
        _check_int(command.get("cooldown"), 0, 3600, "Le délai d'une commande")
        cleaned.append({"names": command.get("names"), "reply": reply, "mod": bool(command.get("mod")),
                        "cooldown": command["cooldown"], "enabled": bool(command.get("enabled")), "alert": alert})
    return cleaned


def _clean_alert(alert) -> dict | None:
    """Un fichier absent n'est pas une erreur : effacé à la main, il empêcherait
    d'enregistrer tous les autres réglages."""
    if alert is None:
        return None
    if not isinstance(alert, dict):
        raise UserError("Alerte invalide.")
    image, sound, text = alert.get("image") or "", alert.get("sound") or "", alert.get("text") or ""
    if image and not (isinstance(image, str) and image in alerts.IMAGES or media.is_image(image)):
        raise UserError("Image inconnue.")
    if sound and not (isinstance(sound, str) and sound in alerts.SOUNDS or media.is_sound(sound)):
        raise UserError("Son inconnu.")
    text = " ".join(text.split()) if isinstance(text, str) else ""
    if len(text) > alerts.MAX_TEXT:
        raise UserError(f"Le texte affiché doit faire {alerts.MAX_TEXT} caractères au plus.")
    if not (image or sound or text):
        raise UserError("Choisis une image, un son ou un texte.")
    for key, what in (("seconds", "La durée"), ("volume", "Le volume"), ("size", "La taille de l'image")):
        _check_int(alert.get(key), *alerts.LIMITS[key], what)
    return {"image": image, "sound": sound, "text": text, **{key: alert[key] for key in alerts.LIMITS}}


def forget_media(name: str) -> dict:
    """Retire un fichier supprimé des commandes qui l'utilisent."""
    with settings_lock():
        settings, changed = load_settings(), False
        chat = settings["chat"]
        for command in (*chat["commands"].values(), *chat["custom"]):
            alert = command.get("alert")
            if not alert or name not in (alert["image"], alert["sound"]):
                continue
            changed = True
            alert.update({key: "" for key in ("image", "sound") if alert[key] == name})
            if not (alert["image"] or alert["sound"] or alert["text"]):
                # Une commande qui ne ferait plus rien bloquerait les autres réglages.
                if command.get("reply") == "":
                    raise UserError(f"!{command['names'][0]} n'a rien d'autre que ce fichier. Supprime d'abord la commande.")
                command["alert"] = None
        if changed:
            write_json(SETTINGS_FILE, settings)
    return settings


def _clean_names(commands: dict, custom: list[dict]):
    """Un mot ne peut lancer qu'une commande, même éteinte : la rallumer plus tard
    ne doit pas en casser une autre. Une commande supprimée, elle, libère ses mots."""
    owners = {}
    everything = [(COMMANDS[key][0], command) for key, command in commands.items()]
    everything += [(command["reply"] or "image et son", command) for command in custom]
    for description, command in everything:
        names = command["names"]
        if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
            raise UserError("Nom de commande invalide.")
        names = list(dict.fromkeys(name.strip().removeprefix("!").lower() for name in names))
        if not names:
            raise UserError("Écris au moins un mot. Pour ne plus utiliser cette commande, décoche-la.")
        if len(names) > MAX_NAMES:
            raise UserError(f"{MAX_NAMES} mots au plus pour une commande.")
        for name in names:
            if not _COMMAND.fullmatch(name):
                raise UserError("Un mot de commande s'écrit avec des lettres et des chiffres, 25 au plus.")
            if command.get("removed"):
                continue
            if name in owners:
                raise UserError(f"!{name} lancerait deux commandes : « {owners[name][:60]} » et « {description[:60]} ».")
            owners[name] = description
        command["names"] = names


def find_command(word: str) -> str | None:
    """Clé de la commande lancée par ce mot du chat."""
    word = word.lower()
    return next((key for key, command in load_settings()["chat"]["commands"].items()
                 if word in command["names"] and not command["removed"]), None)


def find_custom(word: str) -> dict | None:
    """Commande créée par le streamer, lancée par ce mot du chat."""
    word = word.lower()
    return next((command for command in load_settings()["chat"]["custom"] if word in command["names"]), None)


def viewer_commands() -> list[str]:
    """Ce qu'un viewer peut taper, pour !commandes."""
    chat = load_settings()["chat"]
    usable = [c for key, c in chat["commands"].items() if key != "commandes" and not COMMANDS[key][1]]
    usable += [c for c in chat["custom"] if not c["mod"]]
    return ["!" + c["names"][0] for c in usable if c["enabled"]]


def command_name(key: str) -> str:
    """Le mot à citer quand on parle de cette commande dans le chat."""
    return "!" + load_settings()["chat"]["commands"][key]["names"][0]


def _check_int(value, low: int, high: int, what: str):
    if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
        raise UserError(f"{what} doit être un nombre entre {low} et {high}.")


# ── Traduction du thème en CSS ───────────────────────────────────────────────

_RADIUS = {"droit": ("0px", "0px"), "doux": ("5px", "9px"), "rond": ("12px", "22px")}


def _luminance(color: str) -> float:
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ink_on(color: str) -> str:
    """Texte noir ou blanc, selon ce qui se lit le mieux sur cette couleur."""
    lum = _luminance(color)
    return "#ffffff" if 1.05 / (lum + 0.05) > (lum + 0.05) / 0.05 else "#0b0f10"


def theme_css(theme: dict) -> str:
    """Variables CSS du thème. Même calcul dans static/js/theme.js, qui les
    applique en direct pendant qu'on choisit ses couleurs."""
    small, large = _RADIUS[theme["shape"]]
    pairs = {f"--{k}": v for k, v in theme["colors"].items()}
    pairs.update({
        "--on-accent": ink_on(theme["colors"]["accent"]),
        "--on-danger": ink_on(theme["colors"]["danger"]),
        "--font-title": f'"{theme["font_title"]}", "Arial Narrow", sans-serif',
        "--font-body": f'"{theme["font_body"]}", system-ui, sans-serif',
        "--radius": small, "--radius-lg": large,
        "--scheme": "light" if _luminance(theme["colors"]["bg"]) > 0.3 else "dark",
    })
    return ":root{" + ";".join(f"{k}:{v}" for k, v in pairs.items()) + "}"


def font_url(name: str) -> str:
    return f"https://fonts.googleapis.com/css?family={name.replace(' ', '+')}:400,500,600,700&display=swap"
