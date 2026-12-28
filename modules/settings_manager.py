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
from modules.errors import UserError
from modules.file_lock import FileLock
from modules.paths import SETTINGS_FILE
from modules.storage import read_json, write_json

# ── Apparence ────────────────────────────────────────────────────────────────

COLOR_NAMES = ("bg", "panel", "text", "accent", "danger", "success")


def _preset(label, colors, title, body, shape):
    return {
        "label": label,
        "colors": dict(zip(COLOR_NAMES, colors)),
        "font_title": title, "font_body": body, "shape": shape,
    }


PRESETS = {
    "sauvegarde": _preset("Salle de sauvegarde", ("#10262b", "#18363c", "#ecf2ea", "#f4c95d", "#ff7d68", "#86d9a5"),
                          "Saira Condensed", "Atkinson Hyperlegible", "doux"),
    "neon": _preset("Néon Rift", ("#03050b", "#0b1020", "#eef5ff", "#35d9ff", "#ff5d8f", "#70f0c7"),
                    "Oxanium", "Inter", "rond"),
    "braise": _preset("Feu de camp", ("#1f1613", "#2d211c", "#f0e2cf", "#ff9142", "#f2545b", "#a9c46c"),
                      "Cinzel", "Alegreya Sans", "droit"),
    "cartouche": _preset("Cartouche", ("#c3cda0", "#d5ddb8", "#1f2d1a", "#3f6b2a", "#a3291c", "#2c6e49"),
                         "Jersey 15", "Sometype Mono", "droit"),
    "memoire": _preset("Carte mémoire", ("#c9c8d3", "#dedde6", "#23222e", "#2b4fc4", "#b3203a", "#1c6b4a"),
                       "Saira Condensed", "Barlow", "doux"),
    "arcade": _preset("Borne d'arcade", ("#2a1238", "#3b1c4d", "#fff1fb", "#ffd23f", "#ff5a5f", "#4be3b0"),
                      "Bungee", "Rubik", "rond"),
}

# Polices proposées. Le streamer peut aussi taper le nom d'une autre police
# Google ou d'une police installée sur son PC.
FONTS = {
    "title": ["Saira Condensed", "Oxanium", "Cinzel", "Jersey 15", "Bungee", "Teko", "Bebas Neue",
              "Rajdhani", "Orbitron", "Press Start 2P", "Creepster", "MedievalSharp"],
    "body": ["Atkinson Hyperlegible", "Inter", "Barlow", "Rubik", "Alegreya Sans", "Sometype Mono", "Lexend",
             "Nunito Sans"],
}
SHAPES = {"droit": "Angles droits", "doux": "Angles doux", "rond": "Angles ronds"}

SECTIONS = {
    "deaths": "Compteur de morts",
    "objectifs": "Objectifs",
    "career": "Carrière",
    "roadmap": "Jeux prévus",
    "legacy": "Runs terminés",
}

# ── Commandes du chat ────────────────────────────────────────────────────────
# (description, réservée aux modérateurs, délai par défaut en secondes)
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
    # commande, et un !norage ignoré ici laisserait son effet partir sans le timer.
    "norage": ("Ajoute du temps au timer", False, 0),
    # Sans délai pour la même raison ; le bot ne répond qu'à une nouvelle demande.
    "nightmare": ("Demande la difficulté la plus dure (ou !nm)", False, 0),
    "death": ("Compte une mort", True, 0),
    "deathreset": ("Remet les morts du run à zéro", True, 0),
    "timerreset": ("Remet le timer à zéro", True, 0),
    "add": ("Ajoute 1 à un compteur : !add boss", True, 0),
    "next": ("Passe à l'étape suivante", True, 0),
    "split": ("Valide une étape du speedrun", True, 0),
    "essai": ("Commence un nouvel essai", True, 0),
    "finishrun": ("Enregistre le run comme terminé", True, 0),
}

OVERLAY_PARTS = {
    "title": "Jeu et run",
    "route": "Parcours",
    "step": "Étape en cours",
    "chrono": "Chrono",
    "nightmare": "Badge Nightmare",
    "deaths": "Morts",
    "counters": "Compteurs",
    "attempts": "Essais",
    "timer": "Timer no rage",
}
OVERLAY_LAYOUTS = {"bandeau": "Bandeau, en bas de l'écran", "colonne": "Colonne, sur le côté"}

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_FONT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 \-]{0,39}$")


def default_settings() -> dict:
    theme = {k: v for k, v in copy.deepcopy(PRESETS["sauvegarde"]).items() if k != "label"}
    return {
        "channel_name": config.get("TWITCH_CHANNEL") or "Ma chaîne",
        "logo": None,
        "theme": {"preset": "sauvegarde", **theme},
        "sections": {name: True for name in SECTIONS},
        "chat": {
            "commands": {name: {"enabled": True, "cooldown": cooldown}
                         for name, (_, _, cooldown) in COMMANDS.items()},
            "norage": {"minutes": 10, "max_minutes": 0},  # 0 : sans plafond
        },
        "overlay": {
            "layout": "bandeau",
            "parts": {name: name not in ("counters", "attempts", "timer") for name in OVERLAY_PARTS},
            "scale": 100,
            "opacity": 85,
        },
    }


def settings_lock() -> FileLock:
    return FileLock(SETTINGS_FILE)


def load_settings() -> dict:
    """Réglages enregistrés, complétés par les valeurs par défaut : un réglage
    ajouté par une mise à jour apparaît sans rien casser."""
    return _merge(default_settings(), read_json(SETTINGS_FILE, {}) or {})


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
    for key in COLOR_NAMES:
        if not isinstance(theme["colors"].get(key), str) or not _HEX.match(theme["colors"][key]):
            raise UserError("Une couleur doit s'écrire comme #f4c95d.")
    for key in ("font_title", "font_body"):
        if not isinstance(theme[key], str) or not _FONT.match(theme[key]):
            raise UserError("Nom de police invalide : lettres, chiffres, espaces et tirets seulement.")
    if theme["shape"] not in SHAPES:
        raise UserError("Forme d'angles inconnue.")

    for group in (s["sections"], s["overlay"]["parts"]):
        for key in group:
            group[key] = bool(group[key])

    for command in s["chat"]["commands"].values():
        command["enabled"] = bool(command["enabled"])
        _check_int(command["cooldown"], 0, 3600, "Le délai d'une commande")
    _check_int(s["chat"]["norage"]["minutes"], 1, 120, "La durée de !norage")
    _check_int(s["chat"]["norage"]["max_minutes"], 0, 1440, "Le plafond du timer")

    if s["overlay"]["layout"] not in OVERLAY_LAYOUTS:
        raise UserError("Disposition d'overlay inconnue.")
    _check_int(s["overlay"]["scale"], 50, 250, "La taille de l'overlay")
    _check_int(s["overlay"]["opacity"], 0, 100, "L'opacité de l'overlay")
    return s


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
