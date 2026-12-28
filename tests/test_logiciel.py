"""Le logiciel : ouverture sans mot de passe, port."""

import http.server
import os
import subprocess
import sys
import threading

import pytest

import config
from dashboard import app as dashboard_app
from dashboard import auth, bot_process, routes_desktop
from modules import paths
from modules.errors import UserError


@pytest.fixture
def logiciel(monkeypatch):
    monkeypatch.setattr(config, "DESKTOP", True)
    monkeypatch.setenv("DASHBOARD_PASSWORD", "")


@pytest.fixture
def client():
    return dashboard_app.create_app().test_client()


# ── Accès ────────────────────────────────────────────────────────────────────

def test_la_cle_de_la_fenetre_ne_sert_quune_fois(logiciel, client):
    chemin = auth.window_url().split(str(config.DASHBOARD_PORT), 1)[1]
    assert client.get(chemin).location == "/#bienvenue"
    assert client.get("/api/state").status_code == 200
    autre = dashboard_app.create_app().test_client()
    assert autre.get(chemin).location == "/connexion"
    assert autre.get("/api/state").status_code == 401


def test_un_navigateur_nentre_pas_dans_un_logiciel_sans_mot_de_passe(logiciel, client):
    auth.window_url()
    for url in ("/", "/ouvrir", "/ouvrir?cle=", "/ouvrir?cle=faux", "/installation"):
        client.get(url)
        assert client.get("/api/state").status_code == 401, url
    assert client.post("/connexion", json={"password": ""}).status_code == 403
    assert client.post("/connexion", json={}).status_code == 403
    assert client.post("/installation", json={"password": "un-bon-secret"}).status_code == 403


def test_les_fonctions_du_logiciel_restent_fermees_dans_le_navigateur(client):
    client.post("/connexion", json={"password": "été-1234"})
    for route in ("folder", "version", "hotkeys", "update"):
        assert client.post(f"/api/desktop/{route}", json={}).status_code == 404


# ── Emplacements et bot ──────────────────────────────────────────────────────

def test_les_donnees_du_logiciel_sont_hors_du_programme(tmp_path):
    code = ("import sys; sys.frozen = True; sys.path.insert(0, sys.argv[1]);"
            "from modules import paths; print(paths.HOME_DIR); print(paths.USERDATA_DIR)")
    env = {k: v for k, v in os.environ.items() if k != "ROADMAPER_DATA"} | {"APPDATA": str(tmp_path)}
    sortie = subprocess.run([sys.executable, "-c", code, paths.BASE_DIR], env=env, capture_output=True, text=True, check=True)
    assert sortie.stdout.split("\n")[:2] == [str(tmp_path / "RoadMaper"), str(tmp_path / "RoadMaper" / "userdata")]


def test_le_logiciel_lance_le_bot_avec_son_propre_programme(monkeypatch):
    monkeypatch.setattr(bot_process, "FROZEN", True)
    assert bot_process._command() == [sys.executable, "--bot", bot_process.FOLLOW_PARENT]


# ── Port ─────────────────────────────────────────────────────────────────────

@pytest.fixture
def occuper(monkeypatch):
    """Fait répondre un autre programme sur le port du dashboard."""
    serveurs = []

    def _occuper(page: bytes):
        class Reponse(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(page)

            def log_message(self, *args):
                pass
        serveur = http.server.HTTPServer(("127.0.0.1", 0), Reponse)
        threading.Thread(target=serveur.serve_forever, daemon=True).start()
        serveurs.append(serveur)
        monkeypatch.setattr(config, "DASHBOARD_PORT", serveur.server_port)
        monkeypatch.setenv("DASHBOARD_PORT", "")
    yield _occuper
    for serveur in serveurs:
        serveur.shutdown()
        serveur.server_close()


@pytest.mark.skipif(sys.platform != "win32", reason="logiciel Windows")
def test_port_pris(occuper, monkeypatch):
    import logiciel as programme
    messages = []
    monkeypatch.setattr(programme, "_message", messages.append)

    occuper(b"<title>Connexion | RoadMaper</title>")
    with pytest.raises(UserError, match="tourne déjà dans ton navigateur"):
        programme._choose_port()

    occuper(b"un autre programme")
    pris = config.DASHBOARD_PORT
    programme._choose_port()
    assert 5001 <= config.DASHBOARD_PORT < 5060 and config.DASHBOARD_PORT != pris
    assert "recopie son lien" in messages[0]
    with open(paths.ENV_FILE, encoding="utf-8") as f:
        assert f"DASHBOARD_PORT='{config.DASHBOARD_PORT}'" in f.read()
