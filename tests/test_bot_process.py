"""Pannes du bot : ce que le dashboard en montre, et quand il le relance."""

import os
import subprocess
import sys
import textwrap
import time
import types

import pytest
import requests

import bot as bot_module
import config
from dashboard import app as dashboard_app
from dashboard import auth, bot_process
from modules import game_manager, live_state, paths, private_store, twitch_api


@pytest.fixture
def client():
    c = dashboard_app.create_app().test_client()
    with c.session_transaction() as s:
        s["mark"] = auth._session_mark()
    return c


@pytest.fixture
def faux_bot(tmp_path, monkeypatch):
    """Remplace le bot par un petit programme. « essai » y vaut 1 au premier
    lancement, 2 au suivant… Renvoie le nombre de lancements."""
    monkeypatch.setenv("TWITCH_TOKEN", "oauth:faux")
    monkeypatch.setattr(bot_process, "RETRY_DELAYS", (0.05,))
    monkeypatch.setattr(bot_process, "_failures", 0)
    compteur = tmp_path / "essais"

    def installer(code):
        programme = tmp_path / "faux.py"
        programme.write_text(textwrap.dedent(f"""
            import os, sys, time
            sys.path.insert(0, {paths.BASE_DIR!r})
            from modules import live_state
            with open({str(compteur)!r}, "a") as f: f.write("x")
            essai = os.path.getsize({str(compteur)!r})
        """) + textwrap.dedent(code), encoding="utf-8")
        monkeypatch.setattr(bot_process, "_command", lambda: [sys.executable, str(programme)])
        return lambda: compteur.stat().st_size if compteur.exists() else 0

    yield installer
    bot_process.stop_if_ours()


def attendre(condition, secondes=15):
    fin = time.monotonic() + secondes
    while time.monotonic() < fin:
        if condition():
            return True
        time.sleep(0.02)
    return condition()


def etat():
    return bot_process.status()["state"]


# ── Relance automatique ──────────────────────────────────────────────────────

def test_un_bot_tombe_revient_tout_seul(faux_bot):
    essais = faux_bot("""
        if essai < 3:
            live_state.bot_failed("Twitch ne répond pas.")
            sys.exit(1)
        live_state.bot_heartbeat(connected=True, login="robot")
        time.sleep(60)
    """)
    bot_process.start()
    assert attendre(lambda: bot_process.status()["error"] == "Twitch ne répond pas.")
    assert etat() == "retrying"
    assert attendre(lambda: etat() == "connected")
    assert essais() == 3 and bot_process.status()["error"] == ""


def test_un_plantage_brutal_est_rattrape(faux_bot):
    # Son dernier signe de vie le dit connecté, et un ennui de compte y est noté.
    essais = faux_bot("""
        live_state.bot_heartbeat(connected=True, login="robot", error="Compte expiré.", fix="compte")
        if essai == 1:
            os._exit(3)
        time.sleep(60)
    """)
    bot_process.start()
    assert attendre(lambda: essais() == 2)


def test_pas_de_relance_si_le_streamer_doit_agir(faux_bot):
    essais = faux_bot("""
        live_state.bot_failed("La connexion Twitch a expiré.", "compte")
        sys.exit(live_state.NO_RETRY)
    """)
    bot_process.start()
    assert attendre(lambda: not bot_process._is_ours() and bot_process.status()["error"])
    time.sleep(0.3)
    s = bot_process.status()
    assert essais() == 1 and (s["state"], s["fix"], s["can_stop"]) == ("stopped", "compte", False)


def test_arreter_annule_le_prochain_essai(faux_bot, monkeypatch):
    monkeypatch.setattr(bot_process, "RETRY_DELAYS", (0.6,))
    essais = faux_bot("sys.exit(1)")
    bot_process.start()
    assert attendre(lambda: bot_process._next_try is not None)
    assert bot_process.status()["can_stop"]
    bot_process.stop()
    s = bot_process.status()
    assert (s["state"], s["error"], s["can_stop"]) == ("stopped", "", False)
    time.sleep(1)
    assert essais() == 1


def test_reessayer_maintenant(faux_bot, monkeypatch):
    monkeypatch.setattr(bot_process, "RETRY_DELAYS", (3600,))
    essais = faux_bot("""
        if essai == 1:
            sys.exit(1)
        time.sleep(60)
    """)
    bot_process.start()
    assert attendre(lambda: bot_process._next_try is not None)
    bot_process.start()
    assert attendre(lambda: essais() == 2)
    with pytest.raises(bot_process.UserError):
        bot_process.start()  # pas de second bot à côté


# ── Raison de l'arrêt, côté bot ──────────────────────────────────────────────

@pytest.fixture
def twitch(monkeypatch):
    monkeypatch.setattr(twitch_api, "is_configured", lambda: True)
    monkeypatch.setattr(twitch_api, "access_token", lambda: "jeton")
    monkeypatch.setattr(twitch_api, "account", lambda: {"login": "robot", "client_id": twitch_api.client_id()})
    monkeypatch.setattr(twitch_api, "channel_category", lambda chaine: "")
    return monkeypatch


def echec(erreur):
    def lever(*args, **kwargs):
        raise erreur
    return lever


@pytest.mark.parametrize("fonction, erreur, code, fix", [
    ("access_token", twitch_api.TwitchError("Twitch ne répond pas."), 1, ""),
    ("access_token", twitch_api.TwitchAccountError("La connexion Twitch a expiré."), live_state.NO_RETRY, "compte"),
    ("channel_category", twitch_api.TwitchAccountError("Pas de chaîne.", 404, fix="chaine"), live_state.NO_RETRY, "chaine"),
])
def test_le_bot_explique_son_arret(twitch, fonction, erreur, code, fix):
    twitch.setattr(twitch_api, fonction, echec(erreur))
    assert bot_module.main() == code
    s = live_state.bot_status()
    assert (s["error"], s["fix"], s["running"]) == (str(erreur), fix, False)


def test_une_erreur_imprevue_est_montree_et_retentee(twitch):
    twitch.setattr(bot_module, "StreamBot", echec(ValueError("interne")))
    assert bot_module.main() == 1
    assert live_state.bot_status()["error"] == "Le bot a rencontré une erreur inattendue."


@pytest.mark.parametrize("en_ligne, arrete", [(True, False), (False, True)])
def test_le_bot_repart_sil_reste_hors_du_chat(monkeypatch, en_ligne, arrete):
    horloge = iter(range(0, 10_000, 10))
    tours = iter(range(20))

    def dormir(_):
        if next(tours, None) is None:
            raise StopIteration
    arrets = []
    monkeypatch.setattr(bot_module, "time", types.SimpleNamespace(monotonic=lambda: next(horloge), sleep=dormir))
    monkeypatch.setattr(bot_module, "quit_bot", lambda message: arrets.append(message))
    with pytest.raises(StopIteration):
        bot_module.watch_connection(types.SimpleNamespace(is_online=lambda: en_ligne))
    assert bool(arrets) == arrete


# ── Panne de Twitch ou compte à reconnecter ? ────────────────────────────────

@pytest.fixture
def reponse(monkeypatch):
    def installer(status, contenu=None):
        r = requests.Response()
        r.status_code = status
        r.json = lambda: contenu or {}
        monkeypatch.setattr(twitch_api.requests, "request", lambda *a, **kw: r)
    return installer


@pytest.mark.parametrize("status, a_reconnecter", [(400, True), (401, True), (500, False), (503, False)])
def test_renouvellement_refuse(reponse, status, a_reconnecter):
    private_store.set_twitch({"client_id": "abc", "login": "bot", "access_token": "ancien-jeton", "refresh_token": "renouv", "expires_at": 0})
    reponse(status)
    with pytest.raises(twitch_api.TwitchError) as e:
        twitch_api.access_token()
    assert isinstance(e.value, twitch_api.TwitchAccountError) == a_reconnecter
    assert private_store.load()["twitch"]["refresh_token"] == "renouv"


@pytest.mark.parametrize("droits, accepte", [(["chat:read", "chat:edit"], True), (["chat:read"], False), (None, False)])
def test_droits_du_compte(monkeypatch, reponse, droits, accepte):
    monkeypatch.setenv("TWITCH_TOKEN", "oauth:faux")
    reponse(200, {"login": "bot", "client_id": "abc", "scopes": droits})
    if accepte:
        assert twitch_api.account()["login"] == "bot"
    else:
        with pytest.raises(twitch_api.TwitchAccountError):
            twitch_api.account()


# ── Comptes ──────────────────────────────────────────────────────────────────

def test_changer_de_chaine(client, twitch):
    config.save({"TWITCH_CHANNEL": "machaine"})
    relances = []
    twitch.setattr(bot_process, "restart", lambda: relances.append(True))
    changer = lambda: client.post("/api/twitch/channel", json={"channel": "Autre"})

    twitch.setattr(twitch_api, "channel_category", echec(twitch_api.TwitchAccountError("Pas de chaîne.", 404, fix="chaine")))
    assert changer().status_code == 404 and config.get("TWITCH_CHANNEL") == "machaine"

    twitch.setattr(twitch_api, "channel_category", echec(twitch_api.TwitchError("Twitch ne répond pas.")))
    assert changer().json == {"channel": "autre"} and config.get("TWITCH_CHANNEL") == "autre"
    assert relances == []  # bot éteint par le streamer : il le reste

    live_state.bot_failed("Pas de chaîne.", "chaine")
    changer()
    assert relances == [True]
    config.save({"TWITCH_CHANNEL": "machaine"})


def test_se_deconnecter_arrete_le_bot(client, faux_bot):
    faux_bot("time.sleep(60)")
    bot_process.start()
    processus = bot_process._process
    assert client.post("/api/twitch/disconnect", json={}).status_code == 200
    assert processus.poll() is not None and etat() == "stopped"


def test_se_deconnecter_efface_lancienne_erreur(client):
    live_state.bot_failed("La connexion Twitch a expiré.", "compte")
    client.post("/api/twitch/disconnect", json={})
    assert client.get("/api/state").json["live"]["bot"]["error"] == ""


def test_les_comptes_signalent_une_connexion_perdue(client):
    assert client.get("/api/accounts").json["twitch"]["expired"] is False
    live_state.bot_failed("La connexion Twitch a expiré.", "compte")
    assert client.get("/api/accounts").json["twitch"]["expired"] is True


# ── Catégories sans jeu ──────────────────────────────────────────────────────

def test_une_categorie_sans_jeu_garde_le_run(creer):
    fiche = creer()
    live_state.set_current(fiche)
    for categorie in ("Just Chatting", "Music", "Talk Shows & Podcasts", ""):
        live_state.on_category(categorie)
        assert live_state.current_file() == fiche and live_state.unknown_category() is None


def test_le_vrai_bot_rend_son_code_darret():
    """Son attente sur l'entrée standard, ouverte par le dashboard, faisait planter
    Python à la fermeture : le code d'arrêt était perdu, et le bot relancé sans fin."""
    process = subprocess.Popen([sys.executable, os.path.join(paths.BASE_DIR, "bot.py"), bot_process.FOLLOW_PARENT],
                               stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        assert process.wait(timeout=30) == live_state.NO_RETRY  # aucun compte dans les tests
        assert live_state.bot_status()["fix"] == "compte"
    finally:
        process.kill()
        process.stdin.close()
