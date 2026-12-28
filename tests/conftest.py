"""Les tests ne touchent ni au .env ni à userdata/ : tout est redirigé vers un
dossier temporaire, à faire avant le premier import d'un module du projet."""

import os
import shutil
import tempfile

_home = tempfile.mkdtemp(prefix="streamdash_tests_")
os.environ["STREAMDASH_DATA"] = _home
for _name in ("TWITCH_TOKEN", "TWITCH_CLIENT_ID", "STEAM_API_KEY", "STEAM_ID"):
    os.environ[_name] = ""
os.environ["TWITCH_CHANNEL"] = "machaine"
os.environ["DASHBOARD_PASSWORD"] = "été-1234"

import pytest  # noqa: E402

from modules import game_manager, paths  # noqa: E402
from modules.run_model import new_run  # noqa: E402


@pytest.fixture(autouse=True)
def dossier_vide():
    """Chaque test démarre comme une installation neuve."""
    for name in os.listdir(_home):
        if name == "logs":
            continue
        path = os.path.join(_home, name)
        shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
    paths.prepare_dirs()


ETAPES = [{"name": "Manoir", "type": "story"}, {"name": "Jack Baker", "type": "boss"}, {"name": "Fin", "type": "ending"}]


@pytest.fixture
def creer():
    """Crée un run sur le disque et renvoie son nom de fichier."""
    def _creer(game="Resident Evil 7", run_type="histoire", steps=ETAPES, **kwargs):
        return game_manager.create_game(new_run(game, run_type, steps=steps, **kwargs))
    return _creer
