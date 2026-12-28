"""Mise à jour en un clic : ce qui est téléchargé, vérifié, puis lancé."""

import hashlib
import os
import subprocess
import time

import pytest
import requests

import config
import logiciel as programme
from dashboard import app as dashboard_app
from dashboard import auth, bot_process
from modules import updater, version
from modules.errors import UserError

CONTENU = b"MZ" + bytes(range(256)) * 4000


@pytest.fixture
def maj(tmp_path, monkeypatch):
    """Une version 1.3.0 prête à installer ; renvoie de quoi changer ce que GitHub envoie."""
    monkeypatch.setattr(updater, "FOLDER", str(tmp_path / "mise-a-jour"))
    monkeypatch.setattr(updater, "can_install", lambda: True)
    monkeypatch.setattr(updater, "_state", {"step": "", "percent": 0, "error": ""})
    monkeypatch.setattr(version, "installer", lambda: {
        "version": "1.3.0", "name": "RoadMaper-Installation-1.3.0.exe", "url": "https://github.com/x",
        "size": len(CONTENU), "sha256": hashlib.sha256(CONTENU).hexdigest()})

    class Github:
        contenu, url, panne, pendant, lances = CONTENU, "https://release-assets.githubusercontent.com/x", None, None, []

    github = Github()
    github.lances = []

    class Reponse:
        url = property(lambda self: github.url)
        def __enter__(self): return self
        def __exit__(self, *_): pass
        def raise_for_status(self): pass

        def iter_content(self, taille):
            for i in range(0, len(github.contenu), taille):
                if github.pendant:
                    github.pendant()
                yield github.contenu[i:i + taille]
                if github.panne:
                    raise github.panne

    monkeypatch.setattr(updater.requests, "get", lambda url, **kw: Reponse())
    monkeypatch.setattr(updater, "install", github.lances.append)
    return github


def lancer():
    updater.start()
    fin = time.monotonic() + 5
    while updater.state()["step"] == "telechargement" and time.monotonic() < fin:
        time.sleep(0.01)
    time.sleep(0.05)
    return updater.state()


def test_le_fichier_verifie_est_lance(maj):
    assert lancer() == {"step": "installation", "percent": 100, "error": ""}
    [chemin] = maj.lances
    with open(chemin, "rb") as f:
        assert f.read() == CONTENU
    updater.start()  # un second clic ne relance rien
    assert len(maj.lances) == 1


@pytest.mark.parametrize("envoi, message", [
    ({"contenu": CONTENU[:-1] + b"X"}, "pas celui qui a été publié"),
    ({"contenu": CONTENU[:-1]}, "pas celui qui a été publié"),
    ({"contenu": CONTENU + b"X"}, "pas celui qui a été publié"),
    ({"contenu": b""}, "pas celui qui a été publié"),
    ({"url": "http://release-assets.githubusercontent.com/x"}, "pas sûre"),
    ({"panne": requests.ConnectionError()}, "interrompu"),
    ({"panne": OSError("disque plein")}, "place sur le disque"),
])
def test_rien_nest_lance_au_moindre_ecart(maj, envoi, message):
    for nom, valeur in envoi.items():
        setattr(maj, nom, valeur)
    etat = lancer()
    assert etat["step"] == "" and message in etat["error"]
    assert maj.lances == [] and not os.path.exists(updater.FOLDER)


def test_annuler(maj):
    maj.pendant = updater.cancel
    assert lancer() == {"step": "", "percent": 0, "error": ""}
    assert maj.lances == [] and not os.path.exists(updater.FOLDER)
    maj.pendant = None
    assert lancer()["step"] == "installation"  # on peut recommencer


def test_rien_a_installer(maj, monkeypatch):
    monkeypatch.setattr(version, "installer", lambda: None)
    with pytest.raises(UserError):
        updater.start()


def test_une_copie_non_installee_ne_se_remplace_pas(tmp_path, monkeypatch):
    monkeypatch.setattr(updater.sys, "executable", str(tmp_path / "RoadMaper.exe"))
    monkeypatch.setattr(updater.paths, "FROZEN", True)
    assert not updater.can_install()
    (tmp_path / "unins000.exe").write_bytes(b"")
    assert updater.can_install()
    monkeypatch.setattr(updater.paths, "FROZEN", False)
    assert not updater.can_install()


def test_la_page_ne_choisit_pas_le_fichier(maj, monkeypatch):
    monkeypatch.setattr(config, "DESKTOP", True)
    c = dashboard_app.create_app().test_client()
    assert c.post("/api/desktop/update", json={}).status_code == 401 and maj.lances == []
    with c.session_transaction() as s:
        s["mark"] = auth._session_mark()
    c.post("/api/desktop/update", json={"url": "https://pirate.example/a.exe", "path": "C:/Windows/notepad.exe"})
    time.sleep(0.3)
    assert c.get("/api/desktop/update").json["step"] == "installation"
    assert [os.path.basename(p) for p in maj.lances] == ["RoadMaper-Installation-1.3.0.exe"]


def test_linstallateur_part_apres_le_bot_et_sans_les_identifiants(monkeypatch, tmp_path):
    ordre = []
    monkeypatch.setattr(programme, "_installer", str(tmp_path / "i.exe"))
    monkeypatch.setitem(os.environ, "TWITCH_TOKEN", "oauth:secret-du-env")
    monkeypatch.setattr(bot_process, "stop_if_ours", lambda: ordre.append("bot arrêté"))
    monkeypatch.setattr(subprocess, "Popen", lambda args, **kw: ordre.append((args, kw)))
    programme._launch_installer()
    assert ordre[0] == "bot arrêté"
    args, options = ordre[1]
    assert args[0] == str(tmp_path / "i.exe") and {"/MISEAJOUR=1", "/SILENT"} <= set(args)
    assert "oauth:secret-du-env" not in options["env"].values()

    def bloque(*_, **__):
        raise PermissionError("antivirus")
    monkeypatch.setattr(subprocess, "Popen", bloque)
    with pytest.raises(UserError, match="Rien n'a changé"):
        programme._launch_installer()
