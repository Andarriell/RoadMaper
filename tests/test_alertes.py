"""L'image et le son d'une commande : réglages, fichiers du streamer, envoi à OBS."""

import io
import os
import re
import time

import pytest

from dashboard.app import create_app
from modules import alerts, game_manager, live_state, media, paths, private_store
from modules import settings_manager as sm
from modules.storage import read_json, write_json
from tests.test_bot import FauxChat

ALERTE = {"image": "crane", "sound": "chute", "text": "Mort n° {morts}", "seconds": 4, "volume": 70, "size": 100}
RIRE = {"names": ["rire"], "reply": "", "mod": False, "cooldown": 0, "enabled": True, "alert": ALERTE}
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 20
WAV = b"RIFF\0\0\0\0WAVE" + b"\0" * 20


@pytest.fixture
def client():
    client = create_app().test_client()
    assert client.post("/connexion", json={"password": os.environ["DASHBOARD_PASSWORD"]}).status_code == 200
    return client


@pytest.fixture
def chat():
    return FauxChat()


def envoyees():
    return [a["text"] for a in alerts.since(0)["alerts"]]


def regler(cle, **patch):
    return sm.save_settings({"chat": {"commands": {cle: patch}}})


def ajouter(client, contenu, nom, kind="image"):
    return client.post(f"/api/media/{kind}", data={"file": (io.BytesIO(contenu), nom)})


# ── Réglages ─────────────────────────────────────────────────────────────────

def test_rien_au_depart():
    assert all(c["alert"] is None for c in sm.load_settings()["chat"]["commands"].values())


def test_reglages_dune_version_sans_alertes(chat):
    ancienne = {k: v for k, v in RIRE.items() if k != "alert"} | {"reply": "haha"}
    write_json(paths.SETTINGS_FILE, {"chat": {"commands": {"death": {"enabled": True, "names": ["death"], "cooldown": 0}}, "custom": [ancienne]}})
    assert chat.dit("!rire") == ["haha"] and chat.dit("!death", mod=True) == ["💀 Morts : 1"]
    assert envoyees() == []
    assert sm.save_settings({"animations": False})["chat"]["custom"][0]["alert"] is None


@pytest.mark.parametrize("modif", [
    {"image": "inconnue"}, {"image": "../crane"}, {"image": "../../private.json"}, {"image": "cri.mp3"}, {"image": ["crane"]},
    {"image": "x.svg"}, {"sound": "photo.png"}, {"sound": "C:\\a.mp3"}, {"sound": 3}, {"text": "x" * 81}, {"seconds": 1},
    {"seconds": 31}, {"seconds": None}, {"volume": 101}, {"volume": True}, {"size": 49}, {"image": "", "sound": "", "text": " "},
])
def test_alerte_invalide(modif):
    with pytest.raises(sm.UserError):
        regler("death", alert={**ALERTE, **modif})
    assert sm.load_settings()["chat"]["commands"]["death"]["alert"] is None


def test_mettre_puis_enlever():
    assert regler("death", alert={**ALERTE, "intrus": 1})["chat"]["commands"]["death"]["alert"] == ALERTE
    assert regler("death", alert=None)["chat"]["commands"]["death"]["alert"] is None


# ── Dans le chat ─────────────────────────────────────────────────────────────

def test_seule_une_commande_reussie_montre_son_alerte(chat):
    regler("death", alert=ALERTE)
    chat.dit("!death", "viewer")
    assert envoyees() == []
    chat.dit("!death", "modo", mod=True)
    assert envoyees() == ["Mort n° 1"]


def test_une_commande_peut_ne_faire_que_du_bruit(chat):
    sm.save_settings({"chat": {"custom": [{**RIRE, "cooldown": 60, "alert": {**ALERTE, "text": "{pseudo} rit, {jeu}"}}]}})
    assert chat.dit("!rire", "alice") == [] and chat.dit("!rire", "bob") == []
    assert envoyees() == ["alice rit, aucun jeu"]


def test_un_pseudo_ne_peut_pas_lancer_un_autre_remplacement(chat):
    sm.save_settings({"chat": {"custom": [{**RIRE, "alert": {**ALERTE, "text": "{pseudo} {morts}"}}]}})
    chat.dit("!rire", "{morts}")
    assert envoyees() == ["{morts} 0"]


def test_pas_dalerte_quand_la_commande_ne_change_rien(chat, creer):
    regler("norage", enabled=True, alert={**ALERTE, "text": "timer"})
    regler("nightmare", enabled=True, alert={**ALERTE, "text": "dur"})
    sm.save_settings({"chat": {"norage": {"minutes": 10, "max_minutes": 10}}})
    live_state.set_current(creer())
    for _ in range(2):
        chat.dit("!timer")
        chat.dit("!difficile")
    assert envoyees() == ["timer", "dur"]


def test_obs_en_panne_ne_gene_pas_le_chat(chat, monkeypatch):
    regler("death", alert=ALERTE)
    monkeypatch.setattr(alerts, "push", lambda *a: (_ for _ in ()).throw(TimeoutError("verrou")))
    assert chat.dit("!death", "modo", mod=True) == ["💀 Morts : 1"]


# ── File lue par OBS ─────────────────────────────────────────────────────────

def test_une_source_qui_souvre_ne_rejoue_pas_le_passe(monkeypatch):
    alerts.push(ALERTE, "avant")
    depart = alerts.since(None)
    assert depart["alerts"] == []
    alerts.push(ALERTE, "un")
    alerts.push(ALERTE, "deux")
    assert [a["text"] for a in alerts.since(depart["last"])["alerts"]] == ["un", "deux"]
    # Source cachée dans OBS, puis montrée une minute plus tard.
    plus_tard = time.time() + 60
    monkeypatch.setattr(alerts.time, "time", lambda: plus_tard)
    assert alerts.since(depart["last"])["alerts"] == []


def test_fichier_efface_ou_abime_pendant_le_live():
    alerts.push(ALERTE, "un")
    vu = alerts.since(None)["last"]
    os.remove(paths.ALERTS_FILE)
    alerts.push(ALERTE, "deux")
    assert [a["text"] for a in alerts.since(vu)["alerts"]] == ["deux"]
    write_json(paths.ALERTS_FILE, ["n'importe quoi"])
    alerts.push(ALERTE, "trois")
    assert envoyees() == ["trois"]


def test_le_fichier_ne_grossit_pas():
    for i in range(30):
        alerts.push(ALERTE, str(i))
    assert len(read_json(paths.ALERTS_FILE)["alerts"]) == 10


# ── Fichiers du streamer ─────────────────────────────────────────────────────

@pytest.mark.parametrize("contenu,nom,kind,attendu", [
    (PNG, "Chat Ninja !.png", "image", "chat_ninja.png"),
    (PNG, "../../bot.py", "image", "bot.png"),
    (PNG, "C:\\Windows\\x.exe", "image", None),
    (PNG, "con.png", "image", "image_con.png"),
    (PNG, "日本.png", "image", "image.png"),
    (WAV, "Éclat de rire.wav", "son", "eclat_de_rire.wav"),
    (b"ID3" + b"\0" * 20, "a.mp3", "son", "a.mp3"),
    (b"\xff\xfb\x90\x64" + b"\0" * 20, "b.mp3", "son", "b.mp3"),
    (b"OggS" + b"\0" * 20, "c.ogg", "son", "c.ogg"),
])
def test_ajouter_un_fichier(client, contenu, nom, kind, attendu):
    r = ajouter(client, contenu, nom, kind)
    assert r.status_code == 200
    name = r.json["name"]
    assert name == attendu or attendu is None and re.fullmatch(r"[a-z0-9_]+\.png", name)
    assert os.listdir(paths.MEDIA_DIR) == [name]
    assert name in r.json["media"]["images" if kind == "image" else "sounds"]
    servi = client.get(f"/media/{name}")
    assert servi.data == contenu and servi.mimetype.startswith("image/" if kind == "image" else "audio/")


@pytest.mark.parametrize("contenu,kind", [
    (b"<svg onload=alert(1)>", "image"), (WAV, "image"), (PNG, "son"), (b"\xff\xd8\xff\xe0", "son"), (b"", "image"), (b"MZ\x90", "son"),
])
def test_fichier_refuse(client, contenu, kind):
    assert ajouter(client, contenu, "x.png", kind).status_code == 400
    assert media.list_files() == {"images": [], "sounds": []}


def test_fichier_trop_lourd(client):
    assert ajouter(client, PNG + b"\0" * media.MAX_SIZE, "x.png").status_code == 400
    r = ajouter(client, PNG + b"\0" * (media.MAX_SIZE + 1024 * 1024), "x.png")
    assert r.status_code == 413 and "trop lourd" in r.json["error"]
    assert ajouter(client, PNG + b"\0" * (5 * 1024 * 1024), "x.png").status_code == 200


def test_deux_fichiers_du_meme_nom(client):
    assert [ajouter(client, PNG, "x.png").json["name"] for _ in range(3)] == ["x.png", "x_2.png", "x_3.png"]


def test_supprimer_un_fichier_le_retire_des_commandes(client):
    ajouter(client, WAV, "cri.wav", "son")
    regler("death", alert={**ALERTE, "sound": "cri.wav"})
    regler("run", alert={**ALERTE, "image": "", "text": "", "sound": "cri.wav"})
    r = client.delete("/api/media/cri.wav")
    commandes = r.json["settings"]["chat"]["commands"]
    assert commandes["death"]["alert"] == {**ALERTE, "sound": ""} and commandes["run"]["alert"] is None
    assert r.json["media"]["sounds"] == [] and os.listdir(paths.MEDIA_DIR) == []


def test_une_image_fournie_ne_se_supprime_pas(client):
    regler("death", alert=ALERTE)
    assert client.delete("/api/media/crane").status_code == 404
    assert sm.load_settings()["chat"]["commands"]["death"]["alert"] == ALERTE


def test_supprimer_ne_laisse_pas_de_commande_vide(client):
    """Une commande sans réponse ni alerte empêcherait d'enregistrer les autres réglages."""
    ajouter(client, WAV, "cri.wav", "son")
    sm.save_settings({"chat": {"custom": [{**RIRE, "alert": {**ALERTE, "image": "", "text": "", "sound": "cri.wav"}}]}})
    r = client.delete("/api/media/cri.wav")
    assert r.status_code == 400 and "!rire" in r.json["error"]
    assert os.listdir(paths.MEDIA_DIR) == ["cri.wav"]
    assert sm.save_settings({"animations": False})


@pytest.mark.parametrize("nom", ["..%2f..%2fprivate.json", "..%5cprivate.json", "private.json", "x.svg", "x.png.exe", "X.PNG"])
def test_impossible_de_sortir_du_dossier(client, nom):
    private_store.overlay_key()
    assert client.get(f"/media/{nom}").status_code == 404
    assert client.delete(f"/api/media/{nom}").status_code == 404
    assert os.path.exists(paths.PRIVATE_FILE)


# ── Source OBS ───────────────────────────────────────────────────────────────

def test_la_cle_ouvre_les_alertes_en_lecture_seule(client):
    ajouter(client, PNG, "x.png")
    cle, obs = private_store.overlay_key(), create_app().test_client()
    for page in ("/alertes?", "/api/alerts?", "/media/x.png?"):
        assert obs.get(f"{page}key={cle}").status_code == 200
        assert obs.get(f"{page}key=faux").status_code in (302, 401)
    assert obs.post(f"/api/alerts/demo?key={cle}", json={}).status_code == 401
    assert obs.delete(f"/api/media/x.png?key={cle}").status_code == 401
    assert ajouter(obs, PNG, f"y.png?key={cle}").status_code == 401


def test_exemple_pour_placer_la_source(client):
    depart = client.get("/api/alerts").json
    assert depart == {"last": 0, "alerts": []}
    assert client.post("/api/alerts/demo", json={}).json == {"seconds": 60}
    r = client.get("/api/alerts?after=0").json
    assert r["alerts"][0]["demo"] and r["theme"]["preset"] == sm.DEFAULT_PRESET


def test_chaque_image_et_chaque_son_existe():
    """La liste est en Python, les dessins sont des fichiers, les sons et les mouvements du JavaScript."""
    static = os.path.join(paths.BASE_DIR, "dashboard", "static")
    lire = lambda nom: open(os.path.join(static, "js", nom), encoding="utf-8").read()
    assert {f.removesuffix(".svg") for f in os.listdir(os.path.join(static, "alertes"))} == set(alerts.IMAGES)
    assert set(re.findall(r"^  (\w+)\(c, o\)", lire("sounds.js"), re.M)) == set(alerts.SOUNDS)
    niveaux = re.search(r"const LEVEL = \{(.*?)\}", lire("sounds.js"))[1]
    assert set(re.findall(r"(\w+):", niveaux)) == set(alerts.SOUNDS)
    mouvements = re.search(r"const MOVES = \{(.*?)\}", lire("alert.js"), re.S)[1]
    assert set(re.findall(r"(\w+): '", mouvements)) == set(alerts.IMAGES)
    css = open(os.path.join(static, "css", "alert.css"), encoding="utf-8").read()
    assert all(f".alert .{m} " in css for m in re.findall(r": '(\w+)'", mouvements))
    assert sm._clean_alert({k: v for k, v in alerts.DEMO.items() if k != "seconds"} | {"seconds": 30})
