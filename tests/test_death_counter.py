import json
import os

from modules import live_state, paths
from modules import death_counter
from modules.death_counter import DeathCounter


def affiche():
    with open(paths.DEATH_COUNT_FILE) as f:
        return f.read()


def test_deux_instances_voient_le_meme_total():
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


def test_chaque_run_a_son_total(creer):
    histoire, speedrun = creer(), creer(run_type="speedrun")
    deaths = DeathCounter()
    live_state.set_current(histoire)
    deaths.increment()
    deaths.increment()
    live_state.set_current(speedrun)
    assert deaths.count == 0
    assert deaths.get(histoire) == 2


def test_obs_suit_le_run_en_cours(creer):
    a, b = creer(), creer(game="Bloodborne")
    deaths = DeathCounter()
    live_state.set_current(a)
    deaths.increment()
    assert affiche() == "1"
    deaths.increment(b)  # modifié depuis la page Jeux, sans être en direct
    assert affiche() == "1"
    live_state.set_current(b)
    deaths.refresh_display()
    assert affiche() == "1" and deaths.count == 1


def test_decrement_ne_descend_pas_sous_zero():
    assert DeathCounter().decrement() == 0


def test_reprend_l_ancien_format():
    with open(paths.DEATH_COUNT_STATE_FILE, "w") as f:
        json.dump({"count": 7}, f)
    assert DeathCounter().count == 7
    assert affiche() == "7"


def test_demarrage_possible_malgre_un_verrou_abandonne(monkeypatch):
    """Un verrou laissé par un crash récent ne doit pas empêcher le lancement."""
    open(paths.DEATH_COUNT_STATE_FILE + ".lock", "w").close()
    monkeypatch.setattr(death_counter, "LOCK_TIMEOUT", 0.1)
    DeathCounter()
    os.remove(paths.DEATH_COUNT_STATE_FILE + ".lock")
