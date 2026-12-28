"""Fiches partagées entre streamers, et corbeille."""

import json
import os

import pytest

from dashboard import app as dashboard_app
from dashboard import auth
from dashboard.web import deaths
from modules import chrono, game_manager, live_state, paths, sheet_share
from modules.errors import UserError


@pytest.fixture
def client():
    c = dashboard_app.create_app().test_client()
    with c.session_transaction() as s:
        s["mark"] = auth._session_mark()
    return c


def fiche_complete(creer):
    nom = creer(run_type="cent", collectibles=[{"label": "Boss", "icon": "👹", "total": 5}],
                cover="https://static-cdn.jtvnw.net/a.jpg")
    with game_manager.edit_game(nom) as d:
        d["objectifs"] = [{"name": "Sans soin", "desc": "", "done": True}]
        d["current_step"], d["collectibles"]["boss"]["current"] = 2, 3
        d["nightmare"] = {"active": True, "by": "un_viewer"}
    deaths.increment(nom)
    return nom


# ── Partage ──────────────────────────────────────────────────────────────────

def test_exporter_puis_importer(client, creer):
    nom = fiche_complete(creer)
    r = client.get(f"/api/game/{nom}/export")
    assert r.headers["Content-Disposition"] == f'attachment; filename="fiche_{nom}"'
    for prive in ("un_viewer", "current", "done", "days", "chrono", "created"):
        assert prive not in r.text, prive

    r = client.post("/api/games/import", json=r.json)
    assert r.status_code == 201 and r.json["file"] != nom
    avant, apres = game_manager.load_game(nom), game_manager.load_game(r.json["file"])
    assert [(s["name"], s["type"], s.get("boss")) for s in apres["steps"]] == [(s["name"], s["type"], s.get("boss")) for s in avant["steps"]]
    assert (apres["game"], apres["run"]["type"], apres["modules"], apres["cover"]) == (avant["game"], "cent", avant["modules"], avant["cover"])
    assert apres["collectibles"]["boss"] == {"label": "Boss", "icon": "👹", "current": 0, "total": 5}
    assert apres["objectifs"] == [{"name": "Sans soin", "desc": "", "done": False}]
    assert apres["current_step"] == 0 and deaths.get(r.json["file"]) == 0
    assert live_state.current_file() is None  # importer ne touche pas au live


BASE = {"game": "Jeu", "type": "histoire"}


@pytest.mark.parametrize("contenu", [
    {}, {"roadmaper_theme": {}}, {"roadmaper_fiche": []}, {"roadmaper_fiche": {}},
    *({"roadmaper_fiche": {**BASE, **mauvais}} for mauvais in (
        {"game": ["x"]}, {"game": "x" * 5000}, {"type": "inconnu"}, {"type": ["histoire"]}, {"name": 5}, {"modules": "death"},
        {"steps": "non"}, {"steps": [{"name": ""}]}, {"steps": [{"name": "a"}] * 5000}, {"collectibles": {"a": 1}},
        {"collectibles": [1]}, {"collectibles": [{"label": "Boss", "total": -1}]}, {"collectibles": [{"label": "B", "total": 1}] * 101},
        {"steps": [{"name": "a", "type": ["boss"]}]}, {"objectifs": [3]}, {"cover": "https://pirate.example/a.jpg"}, {"cover": "javascript:alert(1)"}, {"steam_appid": "../x"},
    )),
])
def test_fichier_etranger_refuse_sans_rien_creer(client, contenu):
    r = client.post("/api/games/import", json=contenu)
    assert r.status_code == 400 and r.json["error"]
    assert game_manager.list_games() == {}


def test_les_champs_inconnus_sont_ignores():
    data = sheet_share.import_sheet({"roadmaper_fiche": {**BASE, "modules": ["steps", "futur"], "chrono": {"best": 1}, "run": {"status": "termine"}}})
    assert data["modules"]["steps"] and "futur" not in data["modules"]
    assert data["chrono"]["best"] is None and data["run"]["status"] == "en_cours"


def test_un_compteur_garde_sa_cle():
    """!addlife cherche « life_shards » : la clé ne doit pas être refaite d'après le nom."""
    compteurs = [{"key": "life_shards", "label": "Fragments de vie", "total": 16}]
    data = sheet_share.import_sheet({"roadmaper_fiche": {**BASE, "collectibles": compteurs}})
    assert list(data["collectibles"]) == ["life_shards"]
    encore = sheet_share.import_sheet(json.loads(json.dumps(sheet_share.export_sheet(data))))
    assert encore["collectibles"] == data["collectibles"]


@pytest.mark.parametrize("cle", [None, "", "../../x", "Vie !", "<b>", "a" * 41, 5, ["vie"], {"a": 1}])
def test_une_cle_mal_formee_est_refaite_depuis_le_nom(cle):
    compteurs = [{"key": cle, "label": "Fragments de vie", "total": 16}]
    data = sheet_share.import_sheet({"roadmaper_fiche": {**BASE, "collectibles": compteurs}})
    assert list(data["collectibles"]) == ["fragments_de_vie"]


# ── Corbeille ────────────────────────────────────────────────────────────────

def test_restaurer_une_fiche_supprimee(client, creer):
    nom = fiche_complete(creer)
    client.delete(f"/api/game/{nom}")
    (carte,) = client.get("/api/trash").json
    assert (carte["game"], carte["progress"]["done"] > 0) == ("Resident Evil 7", True)
    assert client.post("/api/trash/restore", json={"id": carte["id"]}).json == {"file": nom}
    assert game_manager.load_game(nom)["current_step"] == 2 and deaths.get(nom) == 1
    assert client.get("/api/trash").json == []


def test_restaurer_une_copie_najoute_pas_ses_morts_a_une_autre(client, creer):
    nom = fiche_complete(creer)
    client.post(f"/api/game/{nom}/reset", json={})
    deaths.increment(nom)
    (carte,) = client.get("/api/trash").json
    autre = client.post("/api/trash/restore", json={"id": carte["id"]}).json["file"]
    assert autre != nom and game_manager.load_game(autre)["current_step"] == 2 and game_manager.load_game(nom)["current_step"] == 0
    assert (deaths.get(nom), deaths.get(autre)) == (1, 0)


def test_le_chrono_ne_tourne_pas_dans_la_corbeille(creer):
    nom = creer(run_type="speedrun")
    with game_manager.edit_game(nom) as d:
        chrono.apply(d, "start", 1_000)
    game_manager.delete_game(nom)
    ancien = f"1000000005000_{nom}"
    os.rename(os.path.join(paths.TRASH_DIR, game_manager.list_trash()[0]["id"]), os.path.join(paths.TRASH_DIR, ancien))
    game_manager.restore_game(ancien)
    c = game_manager.load_game(nom)["chrono"]
    assert c["state"] == "paused" and c["elapsed"] == 1000000005000 - 1_000


@pytest.mark.parametrize("nom", ["../settings.json", "1700000000000_../../.env", "1700000000000_absent.json", "settings.json", "", None, 5, ["a"]])
def test_la_corbeille_ne_sort_rien_dautre(client, nom):
    os.makedirs(paths.TRASH_DIR, exist_ok=True)
    assert client.post("/api/trash/restore", json={"id": nom}).status_code == 404


def test_un_fichier_illisible_ne_bloque_pas_la_corbeille(creer):
    game_manager.delete_game(creer())
    for nom, contenu in (("1700000000000_abime.json", "{"), ("1700000000001_liste.json", "[]"), ("notes.txt", "x")):
        with open(os.path.join(paths.TRASH_DIR, nom), "w", encoding="utf-8") as f:
            f.write(contenu)
    assert len(game_manager.list_trash()) == 1
    with pytest.raises(UserError):
        game_manager.restore_game("1700000000000_abime.json")
    assert json.dumps(game_manager.list_games()).count("Resident Evil 7") == 0
