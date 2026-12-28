"""
Raccourcis clavier qui marchent depuis le jeu : actions et touches permises.
L'écoute du clavier est dans dashboard/hotkeys.py.

Une touche choisie ici n'arrive plus aux autres programmes tant que RoadMaper est
ouvert. Les lettres et chiffres exigent donc Ctrl+Maj, sinon le streamer ne
pourrait plus écrire. Alt est exclu : AltGr vaut Ctrl+Alt, et sert à écrire @ ou €.
"""

from modules.errors import UserError

ACTIONS = {
    "death": "Une mort de plus",
    "undeath": "Une mort de moins",
    "step": "Étape suivante, ou chrono d'un speedrun",
    "back": "Revenir à l'étape d'avant",
}

CTRL, SHIFT = "Ctrl+", "Maj+"

# Code Windows de chaque touche. F12 manque : Windows se la réserve.
_ALONE = {
    **{f"F{n}": 0x6F + n for n in range(1, 25) if n != 12},
    **{f"Pavé {n}": 0x60 + n for n in range(10)},
    "Pavé *": 0x6A, "Pavé +": 0x6B, "Pavé -": 0x6D, "Pavé .": 0x6E, "Pavé /": 0x6F,
    "Inser": 0x2D, "Pause": 0x13, "Arrêt défil": 0x91,
}
_WITH_CTRL_SHIFT = {chr(code): code for code in (*range(0x30, 0x3A), *range(0x41, 0x5B))}
KEYS = {**_ALONE, **_WITH_CTRL_SHIFT}


def parse(shortcut: str) -> tuple[bool, bool, int]:
    """« Ctrl+Maj+K » donne (ctrl, maj, code Windows). Lève UserError sinon."""
    ctrl = shortcut.startswith(CTRL)
    rest = shortcut.removeprefix(CTRL)
    shift = rest.startswith(SHIFT)
    name = rest.removeprefix(SHIFT)
    if name not in KEYS:
        raise UserError("Cette touche ne peut pas servir de raccourci.")
    if name in _WITH_CTRL_SHIFT and not (ctrl and shift):
        raise UserError(f"Ajoute Ctrl et Maj : seule, la touche {name} ne marcherait plus pour écrire.")
    if shift and name.startswith("Pavé"):
        raise UserError("Maj change les touches du pavé numérique : utilise-les seules, ou avec Ctrl.")
    if (ctrl or shift) and name in ("Pause", "Arrêt défil"):
        raise UserError(f"Utilise la touche {name} seule.")
    return ctrl, shift, KEYS[name]


def clean(shortcuts: dict) -> dict:
    used = {}
    for action in ACTIONS:
        shortcut = shortcuts[action]
        if not isinstance(shortcut, str):
            raise UserError("Raccourci invalide.")
        if not shortcut:
            continue
        parse(shortcut)
        if shortcut in used:
            raise UserError(f"{shortcut} sert déjà à « {ACTIONS[used[shortcut]]} ».")
        used[shortcut] = action
    return shortcuts
