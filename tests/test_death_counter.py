import json

import pytest

from modules import death_counter
from modules.death_counter import DeathCounter


@pytest.fixture
def fichiers(tmp_path, monkeypatch):
    """Redirige l'état et l'affichage OBS vers un dossier temporaire."""
    state, display = tmp_path / "state.json", tmp_path / "death_count.txt"
    monkeypatch.setattr(death_counter, "_STATE_FILE", str(state))
    monkeypatch.setattr(death_counter, "DEATH_COUNT_FILE", str(display))
    return state, display


def test_deux_instances_voient_le_meme_total(fichiers):
    """Le bot et le dashboard ont chacun leur DeathCounter : une mort ajoutée
    par l'un doit être visible chez l'autre sans qu'il ait à écrire."""
    bot, dashboard = DeathCounter(), DeathCounter()
    bot.increment()
    bot.increment()
    assert dashboard.count == 2
    dashboard.increment()
    assert bot.count == 3
    dashboard.reset()
    assert bot.count == 0


def test_increment_ne_perd_aucune_mort(fichiers):
    state, display = fichiers
    bot, dashboard = DeathCounter(), DeathCounter()
    assert [bot.increment(), dashboard.increment(), bot.increment()] == [1, 2, 3]
    assert json.loads(state.read_text()) == {"count": 3}
    assert display.read_text() == "3"


def test_decrement_ne_descend_pas_sous_zero(fichiers):
    assert DeathCounter().decrement() == 0


def test_demarrage_reprend_le_total_existant(fichiers):
    state, display = fichiers
    state.write_text('{"count": 7}')
    assert DeathCounter().count == 7
    assert display.read_text() == "7"


def test_demarrage_possible_malgre_un_verrou_abandonne(fichiers, monkeypatch):
    """Un verrou laissé par un crash récent ne doit pas empêcher le lancement."""
    state, _ = fichiers
    (state.parent / "state.json.lock").touch()
    monkeypatch.setattr(death_counter, "LOCK_TIMEOUT", 0.1)
    DeathCounter()
