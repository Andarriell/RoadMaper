"""Raccourcis depuis le jeu : touches permises, et effet sur le run en cours."""

import pytest

from dashboard import hotkeys as engine
from dashboard.web import deaths
from modules import game_manager, live_state
from modules.errors import UserError
from modules.hotkeys import ACTIONS, parse
from modules.settings_manager import load_settings, save_settings


def choisir(**touches):
    return save_settings({"hotkeys": touches})["hotkeys"]


# ── Réglage ──────────────────────────────────────────────────────────────────

def test_aucun_raccourci_au_depart():
    assert load_settings()["hotkeys"] == dict.fromkeys(ACTIONS, "")


@pytest.mark.parametrize("touche", ["F9", "Ctrl+F9", "Maj+F13", "Pavé +", "Ctrl+Pavé 1", "Pause", "Ctrl+Maj+K", "Ctrl+Maj+5"])
def test_touches_acceptees(touche):
    assert choisir(death=touche)["death"] == touche


@pytest.mark.parametrize("touche", [
    "K", "Ctrl+C", "Maj+A", "5",             # écrire et copier doivent rester possibles
    "F12", "Entrée", "Alt+F4", "Ctrl+Pause", "Maj+Pavé 1",
    "Maj+Ctrl+K", "f9", " F9", "F99", 9, None, ["F9"],
])
def test_touches_refusees(touche):
    with pytest.raises(UserError):
        choisir(death=touche)
    assert load_settings()["hotkeys"]["death"] == ""


def test_une_touche_ne_sert_qua_une_action():
    choisir(death="F9")
    with pytest.raises(UserError, match="Une mort de plus"):
        choisir(step="F9")
    # Échanger deux touches en une fois reste possible.
    assert choisir(death="F10", step="F9")["step"] == "F9"


def test_une_touche_seule_marche_aussi_en_courant():
    f9 = parse("F9")[2]
    assert engine._wanted({"death": "F9"}) == [("death", (m, f9)) for m in (0, 4, 2, 6)]
    # … sauf si la combinaison a été donnée à une autre action.
    voulu = dict((touches, action) for action, touches in engine._wanted({"death": "F9", "undeath": "Maj+F9"}))
    assert voulu[(0, f9)] == "death" and voulu[(4, f9)] == "undeath"


# ── Effet ────────────────────────────────────────────────────────────────────

def en_cours(creer, **kwargs):
    fiche = creer(**kwargs)
    live_state.set_current(fiche)
    return lambda: game_manager.load_game(fiche)


def test_morts(creer):
    en_cours(creer)
    for action in ("death", "death", "undeath"):
        engine.run_action(action, 0)
    assert deaths.count == 1


def test_etapes_sans_depasser_les_bords(creer):
    fiche = en_cours(creer)
    engine.run_action("back", 0)
    assert fiche()["current_step"] == 0
    for _ in range(9):
        engine.run_action("step", 0)
    assert fiche()["current_step"] == len(fiche()["steps"])
    engine.run_action("back", 0)
    assert fiche()["current_step"] == len(fiche()["steps"]) - 1


def test_speedrun_du_depart_a_larrivee(creer):
    fiche = en_cours(creer, run_type="speedrun")
    engine.run_action("step", 1_000)
    assert fiche()["chrono"]["state"] == "running"
    engine.run_action("step", 5_000)
    engine.run_action("back", 6_000)
    assert fiche()["chrono"]["splits"] == []
    for t in (7_000, 8_000, 9_000):
        engine.run_action("step", t)
    assert fiche()["chrono"]["splits"] == [6_000, 7_000, 8_000]
    # Un appui de trop n'efface pas le temps final.
    engine.run_action("step", 10_000)
    assert fiche()["chrono"]["state"] == "finished"


def test_sans_run_en_cours(caplog):
    with pytest.raises(UserError):
        engine.run_action("step", 0)
    engine._pressed("step")  # dans l'écoute, l'erreur ne doit pas tout arrêter
