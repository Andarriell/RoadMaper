"""Numéro de version et recherche de mise à jour."""

import re

import pytest
import requests

from modules import version
from modules.errors import UserError


@pytest.fixture
def github(monkeypatch):
    """Remplace GitHub ; renvoie la liste des demandes reçues."""
    monkeypatch.setattr(version, "VERSION", "1.2.0")
    monkeypatch.setattr(version, "_latest", "")
    monkeypatch.setattr(version, "_checked_at", None)
    demandes = []

    def installer(contenu=None, status=200, panne=None):
        def get(url, **kwargs):
            demandes.append((url, kwargs))
            if panne:
                raise panne
            r = requests.Response()
            r.status_code, r.url = status, url
            r.json = lambda: contenu
            return r
        monkeypatch.setattr(version.requests, "get", get)
        return demandes
    return installer


def test_le_numero_est_lisible_par_la_fabrication():
    assert re.fullmatch(r"\d+\.\d+\.\d+", version.VERSION)


@pytest.mark.parametrize("tag, attendu", [
    ("v1.2.1", "1.2.1"), ("1.10.0", "1.10.0"), ("v2.0.0", "2.0.0"),
    ("v1.2.0", ""), ("v1.1.9", ""),
    # Rien d'autre qu'un numéro n'arrive jusqu'à la page.
    ("v9.9.9-beta", ""), ("<img src=x>", ""), ("9" * 50 + ".0.0", ""), (None, ""),
])
def test_seule_une_version_plus_recente_est_annoncee(github, tag, attendu):
    github({"tag_name": tag})
    assert version.check() == attendu


def test_github_nest_pas_interroge_a_chaque_fois(github):
    demandes = github({"tag_name": "v1.3.0"})
    assert [version.check(), version.check()] == ["1.3.0", "1.3.0"] and len(demandes) == 1
    version.check(force=True)
    assert len(demandes) == 2


def test_rien_de_personnel_ne_part(github):
    (_, options), = (github({"tag_name": "v1.3.0"}), version.check())[0]
    assert options["headers"]["User-Agent"] == "RoadMaper" and set(options) == {"headers", "timeout"}


EMPREINTE = "sha256:" + "a" * 64
FICHIER = {"name": "RoadMaper-Installation-1.3.0.exe", "size": 17_000_000, "digest": EMPREINTE,
           "browser_download_url": "https://github.com/Andarriell/RoadMaper/releases/download/v1.3.0/RoadMaper-Installation-1.3.0.exe"}


def test_linstallateur_de_la_nouvelle_version_est_retenu(github):
    github({"tag_name": "v1.3.0", "assets": [{"name": "Source.zip"}, FICHIER]})
    version.check()
    assert version.installer() == {"version": "1.3.0", "name": FICHIER["name"], "url": FICHIER["browser_download_url"],
                                   "size": 17_000_000, "sha256": "a" * 64}


@pytest.mark.parametrize("ecart", [
    {"name": "RoadMaper-Installation-1.2.9.exe"}, {"name": "../RoadMaper-Installation-1.3.0.exe"},
    {"browser_download_url": "https://pirate.example/RoadMaper-Installation-1.3.0.exe"},
    {"browser_download_url": FICHIER["browser_download_url"].replace("https", "http")},
    {"browser_download_url": FICHIER["browser_download_url"].replace("Andarriell", "Pirate")},
    {"digest": None}, {"digest": "md5:abc"}, {"size": 0}, {"size": True}, {"size": "17"}, {"size": 10**12},
])
def test_un_installateur_douteux_laisse_seulement_le_lien(github, ecart):
    github({"tag_name": "v1.3.0", "assets": [{**FICHIER, **ecart}]})
    assert version.check() == "1.3.0" and version.installer() is None


def test_pas_dinstallateur_pour_une_version_deja_installee(github):
    ancien = {k: v.replace("1.3.0", "1.2.0") if isinstance(v, str) else v for k, v in FICHIER.items()}
    github({"tag_name": "v1.2.0", "assets": [ancien]})
    assert version.check() == "" and version.installer() is None


def test_aucune_version_publiee(github):
    github(status=404)
    assert version.check() == ""


@pytest.mark.parametrize("reponse", [{"panne": requests.ConnectionError()}, {"status": 403}, {"contenu": ["surprise"]}])
def test_panne_de_github(github, reponse):
    github(**reponse)
    with pytest.raises(UserError):
        version.check()
