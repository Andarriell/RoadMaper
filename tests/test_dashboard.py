"""Routes du dashboard : accès, création de runs, chrono, réglages, overlay."""

import io
import os
import re
import subprocess
import sys
import types

import flask
import pytest

import config
from dashboard import app as dashboard_app
from dashboard import auth, bot_process
from modules import game_manager, live_state, paths, private_store, twitch_api
from modules import settings_manager as sm
from modules.run_model import request_nightmare
from modules.storage import read_json, write_json

MOT_DE_PASSE = "été-1234"


@pytest.fixture(autouse=True)
def configuration(monkeypatch):
    """Rend leurs valeurs aux variables que les routes modifient."""
    for name in ("DASHBOARD_PASSWORD", "TWITCH_CHANNEL", "TWITCH_TOKEN", "STEAM_API_KEY", "STEAM_ID"):
        monkeypatch.setenv(name, os.environ.get(name, ""))
    auth._failures.update(count=0, until=0.0)


@pytest.fixture
def visiteur():
    return dashboard_app.create_app().test_client()


@pytest.fixture
def client(visiteur):
    assert visiteur.post("/connexion", json={"password": MOT_DE_PASSE}).status_code == 200
    return visiteur


# ── Accès ────────────────────────────────────────────────────────────────────

def test_rien_nest_accessible_sans_connexion(visiteur):
    """Parcourt toutes les routes : une nouvelle route oubliée ferait échouer ce test."""
    ouvertes = {"/connexion", "/deconnexion", "/installation", "/static/<path:filename>"}
    for rule in visiteur.application.url_map.iter_rules():
        if rule.rule in ouvertes - {"/deconnexion"}:
            continue
        url = rule.rule.replace("<filename>", "x.json")
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            r = visiteur.open(url, method=method, json={} if method != "GET" else None)
            assert r.status_code == 401 or r.location == "/connexion", f"{method} {url} → {r.status_code}"


def test_cinq_erreurs_bloquent_meme_le_bon_mot_de_passe(visiteur):
    for _ in range(5):
        assert visiteur.post("/connexion", json={"password": "faux"}).status_code == 403
    assert visiteur.post("/connexion", json={"password": MOT_DE_PASSE}).status_code == 429


def test_autre_site_refuse(client):
    r = client.post("/api/settings", json={}, headers={"Origin": "https://pirate.example"})
    assert r.status_code == 403
    assert client.post("/api/settings", json={}, headers={"Origin": "http://localhost"}).status_code == 200
    # Un formulaire HTML, seul envoi possible sans CORS, n'est pas du JSON.
    assert client.post("/api/live", data={"file": "x"}).status_code == 400


def test_premier_lancement(visiteur, monkeypatch):
    monkeypatch.setenv("DASHBOARD_PASSWORD", "")
    assert visiteur.get("/").location == "/installation"
    assert visiteur.get("/api/state").location == "/installation"
    assert visiteur.get("/installation", headers={"Host": "pirate.example"}).status_code == 403
    assert visiteur.post("/installation", json={"password": "court"}).status_code == 400
    assert visiteur.post("/installation", json={"password": "un-bon-secret"}).status_code == 200
    assert visiteur.get("/api/state").status_code == 200
    # Le choix du mot de passe ne peut pas être rejoué par quelqu'un d'autre.
    assert visiteur.post("/installation", json={"password": "autre-secret"}).status_code == 403


def test_changer_le_mot_de_passe_deconnecte_les_autres(client):
    autre = dashboard_app.create_app().test_client()
    autre.post("/connexion", json={"password": MOT_DE_PASSE})
    assert client.post("/api/password", json={"current": "faux", "password": "nouveau-secret"}).status_code == 403
    assert client.post("/api/password", json={"current": MOT_DE_PASSE, "password": "nouveau-secret"}).status_code == 200
    assert client.get("/api/state").status_code == 200
    assert autre.get("/api/state").status_code == 401


def test_flask_ne_charge_pas_le_env_du_dossier_courant(monkeypatch):
    """Sinon une instance de démonstration récupère les vrais identifiants."""
    options = {}
    monkeypatch.setattr(flask.Flask, "run", lambda self, **kw: options.update(kw))
    dashboard_app.run()
    assert options["load_dotenv"] is False
    assert options["host"] == "127.0.0.1"
    assert options["debug"] is False


# ── Runs ─────────────────────────────────────────────────────────────────────

def test_creer_un_speedrun_et_le_chronometrer(client):
    r = client.post("/api/games", json={
        "game": "Hollow Knight", "run_type": "speedrun", "name": "Any %", "live": True,
        "steps": [{"name": "Faux Chevalier", "type": "boss"}, {"name": "Fin", "type": "ending"}],
    })
    assert r.status_code == 201
    f = r.json["file"]
    assert live_state.current_file() == f
    for action in ("start", "split", "split"):
        r = client.post(f"/api/game/{f}/chrono", json={"action": action})
    data = r.json["run"]["data"]
    assert data["chrono"]["state"] == "finished"
    assert data["chrono"]["best"]["total"] == data["chrono"]["splits"][-1]


def test_deuxieme_run_reprend_les_etapes(client, creer):
    source = creer(run_type="histoire")
    r = client.post("/api/games", json={"game": "Resident Evil 7", "run_type": "cent", "copy_from": source})
    copie = game_manager.load_game(r.json["file"])
    assert r.json["file"] != source
    assert [s["name"] for s in copie["steps"]] == ["Manoir", "Jack Baker", "Fin"]
    assert copie["current_step"] == 0


def test_une_installation_neuve_est_vide(client):
    assert client.get("/api/games").json == []
    state = client.get("/api/state").json
    assert state["run"] is None and state["live"]["current"] is None
    assert state["legacy"]["runs"] == [] and state["roadmap"]["games"] == []
    assert not any(v for v in state["career"].values())


def test_association_vers_une_fiche_absente(client):
    """Le jeu doit quand même être proposé à l'ajout."""
    game_manager.link_category("Bloodborne", "bloodborne.json")
    live_state.on_category("Bloodborne")
    assert client.get("/api/state").json["live"]["unknown_category"] == "Bloodborne"


def test_remettre_une_fiche_a_zero(client, creer):
    f, autre = creer(run_type="cent", collectibles=[{"label": "Boss", "total": 5}]), creer(game="Bloodborne")
    live_state.set_current(f)
    with game_manager.edit_game(f) as data:
        data["current_step"] = 2
        data["collectibles"]["boss"].update(current=3, current_name="Jack")
        data["objectifs"] = [{"name": "Sauver Mia", "desc": "", "done": True}]
        data["checklist"]["steam"] = {"label": "Succès", "items": [{"name": "Un", "desc": "", "done": True}]}
        data["run"].update(status="termine", finished="01/01/2026")
        data["nightmare"].update(active=True, by="alice")
    avant = game_manager.load_game(f)
    for cible in (f, autre):
        client.post(f"/api/game/{cible}/death", json={"action": "increment"})

    run = client.post(f"/api/game/{f}/reset", json={}).json["run"]
    d = run["data"]
    assert run["deaths"] == 0 and d["current_step"] == 0 and d["collectibles"]["boss"]["current"] == 0
    assert d["run"]["status"] == "en_cours" and d["run"]["days"] == [] and d["nightmare"]["by"] is None
    assert d["objectifs"] == [{"name": "Sauver Mia", "desc": "", "done": False}]
    # Ce qui a été préparé reste, et les succès aussi tant qu'on ne le demande pas.
    assert d["steps"] == avant["steps"] and d["collectibles"]["boss"]["total"] == 5
    assert d["checklist"]["steam"]["items"][0]["done"] is True
    with open(paths.DEATH_COUNT_FILE) as obs:
        assert obs.read() == "0"
    assert client.get(f"/api/state?run={autre}").json["run"]["deaths"] == 1

    [copie] = os.listdir(paths.TRASH_DIR)
    assert read_json(os.path.join(paths.TRASH_DIR, copie))["current_step"] == 2
    d = client.post(f"/api/game/{f}/reset", json={"achievements": True}).json["run"]["data"]
    assert d["checklist"]["steam"]["items"][0]["done"] is False
    assert len(os.listdir(paths.TRASH_DIR)) == 2
    assert client.post("/api/game/absent.json/reset", json={}).status_code == 404


def test_la_remise_a_zero_garde_le_record_sauf_demande(client, creer):
    f = creer(run_type="speedrun")
    for action in ("start", "split", "split", "split", "reset", "start"):
        client.post(f"/api/game/{f}/chrono", json={"action": action})
    c = client.post(f"/api/game/{f}/reset", json={}).json["run"]["data"]
    assert c["chrono"]["state"] == "idle" and c["attempts"]["count"] == 0
    assert c["chrono"]["best"] and len(c["chrono"]["golds"]) == 3
    c = client.post(f"/api/game/{f}/reset", json={"record": True}).json["run"]["data"]
    assert c["chrono"]["best"] is None and c["chrono"]["golds"] == []


def test_morts_et_suppression(client, creer):
    f = creer()
    client.post("/api/live", json={"file": f})
    client.post(f"/api/game/{f}/death", json={"action": "increment"})
    assert client.get("/api/state").json["run"]["deaths"] == 1
    assert client.delete(f"/api/game/{f}").status_code == 200
    assert client.get("/api/state").json["run"] is None


def test_une_fiche_recreee_repart_a_zero_mort(client):
    jeu = {"game": "Resident Evil 7", "run_type": "histoire", "live": True}
    f = client.post("/api/games", json=jeu).json["file"]
    client.post(f"/api/game/{f}/death", json={"action": "increment"})
    client.delete(f"/api/game/{f}")
    assert client.post("/api/games", json=jeu).json["file"] == f
    assert client.get("/api/state").json["run"]["deaths"] == 0


@pytest.mark.parametrize("nom", ["../../.env", "..%2f..%2f.env", "private.json", "C:x.json"])
def test_impossible_de_sortir_du_dossier_des_jeux(client, nom):
    for r in (client.post(f"/api/game/{nom}/update", json={"field": "run.name", "value": "x"}), client.delete(f"/api/game/{nom}")):
        assert r.status_code in (400, 404, 405)


@pytest.mark.parametrize("charge", [{}, {"game": "", "run_type": "libre"}, {"game": "X", "run_type": "inconnu"},
                                    {"game": ["X"], "run_type": "libre"}, {"game": "X", "run_type": "libre", "steps": "abc"},
                                    {"game": "X", "run_type": "libre", "copy_from": ["a"]}])
def test_creation_invalide_repond_sans_planter(client, charge):
    assert client.post("/api/games", json=charge).status_code < 500


def test_nightmare_de_la_demande_a_la_fin_du_run(client, creer):
    f = creer()
    live_state.set_current(f)
    en_attente = lambda: client.get("/api/state").json["live"]["nightmare"]
    badge = lambda: client.get("/api/overlay").json["run"]["nightmare"]
    repondre = lambda value: client.post(f"/api/game/{f}/update", json={"field": "nightmare", "value": value})

    def demander(qui):
        with game_manager.edit_game(f, played=False) as data:
            return request_nightmare(data, qui)

    assert en_attente() is None and badge() is False
    assert demander("alice") is True
    assert en_attente() == "alice" and badge() is False  # rien à l'écran avant l'accord du streamer
    repondre(False)
    assert en_attente() is None and badge() is False
    assert demander("bob") is True  # un refus n'empêche pas de redemander
    repondre(True)
    assert en_attente() is None and badge() is True
    assert demander("carl") is False

    # Un autre run du même jeu ne reprend pas le mode, et finir le run le coupe.
    copie = client.post("/api/games", json={"game": "Resident Evil 7", "run_type": "defi", "copy_from": f}).json["file"]
    assert game_manager.load_game(copie)["nightmare"]["active"] is False
    assert client.post(f"/api/game/{f}/finish", json={}).status_code == 200
    assert badge() is False


# ── Réglages ─────────────────────────────────────────────────────────────────

def test_theme_enregistre_puis_applique_dans_la_page(client):
    theme = client.post("/api/settings", json={"theme": {"preset": "perso", "colors": {"accent": "#123456"}}}).json["theme"]
    assert theme["colors"]["accent"] == "#123456"
    assert "#123456" in client.get("/").text


@pytest.mark.parametrize("couleur", ["red;}</style><script>", "#12", 5, None])
def test_couleur_invalide_ne_passe_pas_dans_le_css(client, couleur):
    client.post("/api/settings", json={"theme": {"preset": "perso", "colors": {"accent": couleur}}})
    page = client.get("/").text
    assert page.count("</style>") == 1


@pytest.mark.parametrize("preset, attendu", [("sauvegarde", "neon"), ("perso", "perso")])
def test_theme_enregistre_par_une_ancienne_version(client, preset, attendu):
    """« Salle de sauvegarde » n'est plus dans la liste : le thème par défaut le
    remplace, et l'enregistrement marche toujours. Un thème personnel ne bouge pas."""
    ancien = {"preset": preset, "colors": {"bg": "#10262b", "panel": "#18363c", "text": "#ecf2ea", "accent": "#f4c95d", "danger": "#ff7d68", "success": "#86d9a5"},
              "font_title": "Saira Condensed", "font_body": "Atkinson Hyperlegible", "shape": "doux"}
    write_json(paths.SETTINGS_FILE, {"channel_name": "Ma chaîne", "theme": ancien})
    r = client.post("/api/settings", json={"channel_name": "Autre nom"})
    assert r.status_code == 200
    assert r.json["theme"] == (sm._preset_theme("neon") if attendu == "neon" else {**ancien, "decor": "aucun"})
    assert r.json["theme"]["preset"] == attendu


def test_un_theme_de_la_liste_suit_ses_retouches(client):
    write_json(paths.SETTINGS_FILE, {"theme": {"preset": "braise", "colors": {"bg": "#1f1613"}}})
    theme = client.post("/api/settings", json={"animations": False}).json["theme"]
    assert theme["colors"] == sm.PRESETS["braise"]["colors"] and theme["decor"] == "flammes"


def test_decor_inconnu_refuse(client):
    r = client.post("/api/settings", json={"theme": {"preset": "perso", "decor": "x] {} body {display:none"}})
    assert r.status_code == 400
    assert sm.load_settings()["theme"]["decor"] == sm.PRESETS[sm.DEFAULT_PRESET]["decor"]


def test_chaque_decor_est_dessine_partout():
    """Un décor existe à trois endroits : la liste, le dessin animé et l'ambiance de l'overlay."""
    static = os.path.join(paths.BASE_DIR, "dashboard", "static")
    lire = lambda *nom: open(os.path.join(static, *nom), encoding="utf-8").read()
    attendus = set(sm.DECORS) - {sm.NO_DECOR}
    assert set(re.findall(r"^  (\w+): `", lire("js", "decor.js"), re.M)) == attendus
    assert set(re.findall(r"^\[data-decor=(\w+)\]", lire("css", "decor.css"), re.M)) == attendus
    assert {p["decor"] for p in sm.PRESETS.values()} == attendus


@pytest.mark.parametrize("cle", sm.PRESETS)
def test_chaque_theme_se_lit(cle):
    """Au moins 4,5 de contraste, le seuil d'accessibilité WCAG AA pour du texte."""
    couleurs = sm.PRESETS[cle]["colors"]
    lum = lambda nom: sm._luminance(couleurs[nom]) + 0.05
    for encre in ("text", "accent", "danger", "success"):
        for fond in ("bg", "panel"):
            clair, sombre = sorted((lum(encre), lum(fond)), reverse=True)
            assert clair / sombre >= 4.5, f"{encre} sur {fond}"


@pytest.mark.parametrize("noms", [[], [""], ["deux mots"], ["/ban"], ["a" * 26], ["<b>"], ["a", "b", "c", "d", "e", "f"], "mort", [1], None, ["run"]])
def test_nom_de_commande_refuse(client, noms):
    avant = sm.load_settings()
    assert client.post("/api/settings", json={"chat": {"commands": {"death": {"names": noms}}}}).status_code == 400
    assert sm.load_settings() == avant


def test_nom_deja_pris_par_une_commande_eteinte(client):
    client.post("/api/settings", json={"chat": {"commands": {"roadmap": {"enabled": False}}}})
    r = client.post("/api/settings", json={"chat": {"commands": {"death": {"names": ["roadmap"]}}}})
    assert r.status_code == 400 and "Les jeux prévus" in r.json["error"]


COMMANDE = {"names": ["!Discord"], "reply": "  Rejoins\n le serveur ", "mod": False, "cooldown": 10, "enabled": True, "alert": None}


def test_creer_puis_supprimer_une_commande(client):
    creer = lambda *commandes: client.post("/api/settings", json={"chat": {"custom": list(commandes)}})
    assert creer({**COMMANDE, "intrus": 1}).json["chat"]["custom"] == [{**COMMANDE, "names": ["discord"], "reply": "Rejoins le serveur"}]
    r = client.post("/api/settings", json={"chat": {"commands": {"death": {"names": ["discord"]}}}})
    assert r.status_code == 400 and "Rejoins le serveur" in r.json["error"]
    assert creer().json["chat"]["custom"] == []


def test_supprimer_puis_remettre_une_commande_de_roadmaper(client):
    regler = lambda **patch: client.post("/api/settings", json={"chat": {"commands": {"roadmap": patch}}})
    regler(names=["prevus"], cooldown=45)
    r = regler(removed=True)
    assert r.json["chat"]["commands"]["roadmap"] == {"enabled": False, "names": ["prevus"], "cooldown": 45, "removed": True, "alert": None}
    assert not regler(enabled=True).json["chat"]["commands"]["roadmap"]["enabled"]
    assert regler(names=["<b>"]).status_code == 400

    # Son mot est libre, mais il faut le rendre avant de la remettre.
    client.post("/api/settings", json={"chat": {"custom": [{**COMMANDE, "names": ["prevus"]}]}})
    r = regler(removed=False, enabled=True)
    assert r.status_code == 400 and "Rejoins le serveur" in r.json["error"]
    client.post("/api/settings", json={"chat": {"custom": []}})
    assert regler(removed=False, enabled=True).json["chat"]["commands"]["roadmap"] == {
        "enabled": True, "names": ["prevus"], "cooldown": 45, "removed": False, "alert": None}


@pytest.mark.parametrize("modif", [
    {"names": ["run"]}, {"names": []}, {"names": None}, {"reply": "   "}, {"reply": "x" * 401}, {"reply": "/ban alice"},
    {"reply": None}, {"cooldown": -1}, {"cooldown": "10"}, {"cooldown": None},
])
def test_commande_creee_invalide(client, modif):
    assert client.post("/api/settings", json={"chat": {"custom": [{**COMMANDE, **modif}]}}).status_code == 400
    assert sm.load_settings()["chat"]["custom"] == []


@pytest.mark.parametrize("liste", [None, "texte", {"a": 1}, ["texte"], [COMMANDE, COMMANDE], [{**COMMANDE, "names": [f"c{i}"]} for i in range(51)]])
def test_liste_de_commandes_invalide(client, liste):
    assert client.post("/api/settings", json={"chat": {"custom": liste}}).status_code == 400


def test_textes_du_timer_et_de_la_difficulte(client):
    r = client.post("/api/settings", json={"chat": {"norage": {"label": " zen  attitude "}, "nightmare": {"label": "Enfer"}}})
    assert r.status_code == 200
    assert client.get("/api/overlay").json["labels"] == {"norage": "zen attitude", "nightmare": "Enfer"}
    for texte in ("", "   ", "x" * 31, 3):
        assert client.post("/api/settings", json={"chat": {"norage": {"label": texte}}}).status_code == 400


def test_logo(client):
    png = b"\x89PNG\r\n\x1a\n" + b"\0" * 20
    envoyer = lambda contenu, nom: client.post("/api/settings/logo", data={"logo": (io.BytesIO(contenu), nom)})
    assert envoyer(png, "../../x.png").json == {"logo": "logo.png"}
    assert client.get("/logo").data == png
    assert envoyer(b"<svg onload=alert(1)>", "image.png").status_code == 400
    assert envoyer(png + b"\0" * (2 * 1024 * 1024), "gros.png").status_code == 400
    client.delete("/api/settings/logo")
    assert client.get("/logo").status_code == 404


def test_ordre_des_listes_conserve(client):
    """Flask trie les clés JSON par défaut, ce qui mélangeait thèmes et commandes."""
    page = client.get("/").text
    assert page.index('"histoire"') < page.index('"cent"') < page.index('"speedrun"') < page.index('"defi"')


def test_les_comptes_ne_renvoient_aucun_secret(client, monkeypatch):
    monkeypatch.setenv("STEAM_API_KEY", "A" * 32)
    monkeypatch.setenv("TWITCH_TOKEN", "oauth:secret-du-env")
    private_store.set_twitch({"client_id": "abc", "login": "bot", "access_token": "secret-acces", "refresh_token": "secret-renouv", "expires_at": 0})
    for url in ("/", "/api/accounts", "/api/state"):
        texte = client.get(url).text
        assert "secret-" not in texte and "A" * 32 not in texte


def test_connexion_twitch_par_code(client, monkeypatch):
    etapes, demandes, lances = iter([None, "monbot"]), [], []
    monkeypatch.setattr(bot_process, "start_if_ready", lambda: lances.append(True))
    monkeypatch.setattr(twitch_api, "start_device_login", lambda app_id: demandes.append(app_id) or {
        "device_code": "confidentiel", "user_code": "ABCD", "verification_uri": "https://www.twitch.tv/activate", "expires_in": 1800, "interval": 5})
    monkeypatch.setattr(twitch_api, "finish_device_login", lambda app_id, code: next(etapes))
    config.save({"TWITCH_CHANNEL": ""})
    r = client.post("/api/twitch/connect", json={"client_id": "x" * 30})
    assert r.json["user_code"] == "ABCD" and "confidentiel" not in r.text
    # Sans identifiant, c'est l'application RoadMaper : rien à déclarer.
    client.post("/api/twitch/connect", json={})
    assert demandes == ["x" * 30, twitch_api.DEFAULT_CLIENT_ID] and twitch_api.DEFAULT_CLIENT_ID
    assert client.post("/api/twitch/poll", json={}).json == {"login": None}
    assert lances == []
    assert client.post("/api/twitch/poll", json={}).json == {"login": "monbot"}
    assert config.get("TWITCH_CHANNEL") == "monbot"
    assert lances == [True]  # le bot rejoint le chat sans autre clic


# ── Overlay ──────────────────────────────────────────────────────────────────

def test_la_cle_overlay_nouvre_que_loverlay(visiteur, creer):
    live_state.set_current(creer())
    cle = private_store.overlay_key()
    assert visiteur.get(f"/overlay?key={cle}").status_code == 200
    assert visiteur.get(f"/api/overlay?key={cle}").json["run"]["game"] == "Resident Evil 7"
    assert visiteur.get("/api/overlay?key=faux").status_code == 401
    assert visiteur.get(f"/api/state?key={cle}").status_code == 401
    assert visiteur.post(f"/api/settings?key={cle}", json={}).status_code == 401
    private_store.renew_overlay_key()
    assert visiteur.get(f"/api/overlay?key={cle}").status_code == 401


# ── Bot lancé par le dashboard ───────────────────────────────────────────────

def test_le_bot_ne_survit_pas_au_dashboard(tmp_path):
    """Fenêtre fermée d'un coup : aucun nettoyage ne s'exécute côté dashboard, et
    un bot orphelin continuerait à répondre dans le chat."""
    faux_bot = tmp_path / "faux_bot.py"
    faux_bot.write_text(
        "import sys, threading, time\n"
        f"sys.path.insert(0, {paths.BASE_DIR!r})\n"
        "import bot\n"
        "threading.Thread(target=bot.stop_with_dashboard, daemon=True).start()\n"
        "print('pret', flush=True)\n"
        "time.sleep(60)\n", encoding="utf-8")
    process = subprocess.Popen([sys.executable, str(faux_bot)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        assert process.stdout.readline().strip() == b"pret"
        assert process.poll() is None
        process.stdin.close()  # ce que fait le système quand le dashboard meurt
        assert process.wait(timeout=10) == 0
    finally:
        process.kill()
        process.stdout.close()


def test_le_dashboard_demande_au_bot_de_le_suivre(monkeypatch):
    lance = {}
    monkeypatch.setenv("TWITCH_TOKEN", "oauth:faux")
    monkeypatch.setattr(bot_process, "_process", None)
    faux = types.SimpleNamespace(poll=lambda: 0, wait=lambda: 0)
    monkeypatch.setattr(bot_process.subprocess, "Popen", lambda args, **kw: lance.update(args=args, **kw) or faux)
    bot_process.start()
    assert bot_process.FOLLOW_PARENT in lance["args"]
    assert lance["stdin"] is subprocess.PIPE
    with open(os.path.join(paths.BASE_DIR, "bot.py"), encoding="utf-8") as f:
        assert bot_process.FOLLOW_PARENT in f.read()


# ── Succès Steam ─────────────────────────────────────────────────────────────

@pytest.fixture
def succes(monkeypatch):
    demandes = []

    def load(key, steam_id, appid, previous=()):
        demandes.append((appid, [i["name"] for i in previous if i["done"]]))
        return ([{"name": "Un", "desc": "", "done": bool(previous), "hidden": False, "icon": "", "icon_gray": ""}] if appid != 404 else []), "Coche-les."
    monkeypatch.setattr("dashboard.routes_runs.steam_manager.load_achievements", load)
    return demandes


def test_relier_une_fiche_a_steam(client, creer, succes):
    fiche = creer()
    url = f"/api/game/{fiche}/steam"
    assert client.post(url, json={}).status_code == 400  # pas encore reliée
    for mauvais in ("12", 0, -5, True, 1.5):
        assert client.post(url, json={"appid": mauvais}).status_code == 400
    # Jeu sans succès : la fiche n'est pas reliée pour rien.
    assert client.post(url, json={"appid": 404}).status_code == 404
    assert not game_manager.load_game(fiche).get("steam_appid")
    r = client.post(url, json={"appid": 1145360}).json
    assert r["note"] == "Coche-les." and r["run"]["data"]["steam_appid"] == 1145360 and r["run"]["data"]["modules"]["checklist"]
    client.post(f"/api/game/{fiche}/update", json={"field": "checklist.steam.items.0.done", "value": True})
    client.post(url, json={})
    assert succes[-1] == (1145360, ["Un"])


def test_creer_un_run_avec_ses_succes_sans_cle(client, succes):
    r = client.post("/api/games", json={"game": "Hades", "run_type": "cent", "steam_appid": 1145360})
    assert r.status_code == 201 and r.json["warning"] == "Coche-les."
    assert game_manager.load_game(r.json["file"])["checklist"]["steam"]["items"][0]["name"] == "Un"


# ── Construire le parcours en jouant ─────────────────────────────────────────

def noms(fiche):
    d = game_manager.load_game(fiche)
    return [s["name"] for s in d["steps"]], d["current_step"]


def test_construire_en_jouant(client, creer):
    fiche = creer(steps=[])
    aller = lambda **p: client.post(f"/api/game/{fiche}/go", json=p)
    assert aller(name="Manoir").status_code == 200 and noms(fiche) == (["Manoir"], 0)
    aller(name="Jack Baker", type="boss")
    assert noms(fiche) == (["Manoir", "Jack Baker"], 1)
    # « J'ai fini le jeu » cliqué trop tôt : la suite reprend au bout.
    client.post(f"/api/game/{fiche}/update", json={"field": "current_step", "value": 2})
    aller(name="Bateau")
    assert noms(fiche) == (["Manoir", "Jack Baker", "Bateau"], 2)
    assert len({s["id"] for s in game_manager.load_game(fiche)["steps"]}) == 3
    for mauvais in ({"name": ""}, {"name": "x" * 101}, {"name": "a", "type": "inconnu"}, {"name": "a", "type": ["boss"]}, {}):
        assert aller(**mauvais).status_code == 400
    assert noms(fiche) == (["Manoir", "Jack Baker", "Bateau"], 2)


def test_une_fin_deja_posee_reste_au_bout(client, creer):
    fiche = creer(steps=[{"name": "Manoir", "type": "story"}, {"name": "Fin", "type": "ending"}])
    client.post(f"/api/game/{fiche}/go", json={"name": "Cave"})
    assert noms(fiche) == (["Manoir", "Cave", "Fin"], 1)


def test_un_speedrun_ne_se_construit_pas_en_jouant(client, creer):
    fiche = creer(run_type="speedrun")
    assert client.post(f"/api/game/{fiche}/go", json={"name": "Cave"}).status_code == 400


# ── Overlay d'exemple ────────────────────────────────────────────────────────

def test_exemple_dans_loverlay(client, creer, monkeypatch):
    from dashboard import routes_overlay
    monkeypatch.setattr(routes_overlay, "_demo_until", 0.0)
    cle, obs = private_store.overlay_key(), dashboard_app.create_app().test_client()  # OBS n'est pas connecté
    vu = lambda suite="": obs.get(f"/api/overlay?key={cle}{suite}").json["run"]
    assert vu() is None and vu("&demo=1")["name"] == "Exemple"
    # L'aperçu n'a rien changé dans OBS ; le bouton, si.
    assert vu() is None
    assert obs.post(f"/api/overlay/demo?key={cle}", json={"on": True}).status_code == 401
    assert client.post("/api/overlay/demo", json={"on": True}).json == {"seconds": 300}
    assert vu()["name"] == "Exemple"
    # Même forme qu'un vrai run, qui passe toujours avant.
    exemple = vu()
    live_state.set_current(creer())
    assert vu()["game"] == "Resident Evil 7" and vu("&demo=1").keys() == exemple.keys()
    assert vu()["progress"].keys() == exemple["progress"].keys() and vu()["modules"].keys() == exemple["modules"].keys()
