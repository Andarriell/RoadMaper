import pytest
import requests

from modules import steam_manager
from modules.steam_manager import build_checklist_items

VIDE = {"hidden": False, "icon": "", "icon_gray": ""}


def test_build_checklist_items_normal():
    schema = [
        {"name": "ACH_WIN", "displayName": "Victoire", "description": "Gagner une partie"},
        {"name": "ACH_LOSE", "displayName": "Défaite", "description": "Perdre une partie"},
    ]
    player_achievements = {"ACH_WIN": 1, "ACH_LOSE": 0}
    items = build_checklist_items(schema, player_achievements)
    assert items == [
        {"name": "Victoire", "desc": "Gagner une partie", "done": True, **VIDE},
        {"name": "Défaite", "desc": "Perdre une partie", "done": False, **VIDE},
    ]


def test_build_checklist_items_achievement_absent_du_joueur():
    """Un succès présent dans le schéma mais absent de la réponse joueur
    (ne devrait pas arriver mais l'API Steam n'est pas garantie) reste non
    déverrouillé plutôt que de faire planter la fusion."""
    schema = [{"name": "ACH_SECRET", "displayName": "Secret", "description": ""}]
    items = build_checklist_items(schema, {})
    assert items == [{"name": "Secret", "desc": "", "done": False, **VIDE}]


def test_build_checklist_items_schema_vide():
    assert build_checklist_items([], {"ACH_WIN": 1}) == []


def test_build_checklist_items_sans_display_name():
    """Si le schéma n'a pas de displayName (rare), on retombe sur l'apiname
    technique plutôt que de planter."""
    schema = [{"name": "ACH_RAW", "description": "desc"}]
    items = build_checklist_items(schema, {})
    assert items[0]["name"] == "ACH_RAW"


@pytest.mark.parametrize("url, nom", [
    ("https://steamcdn-a.akamaihd.net/steamcommunity/public/images/apps/8870/97fc18.jpg", "97fc18.jpg"),
    ("https://ailleurs.example/x.jpg?suivi=1", ""), ("https://steam/images/", ""), ("", ""), (None, ""), (3, ""),
])
def test_image_dun_succes(url, nom):
    item = build_checklist_items([{"name": "A", "icon": url, "icongray": url}], {})[0]
    assert (item["icon"], item["icon_gray"]) == (nom, nom)


SCHEMA = [{"name": "A", "displayName": "Visible", "description": "Du schéma", "hidden": 0},
          {"name": "B", "displayName": "Caché", "hidden": 1}]


@pytest.fixture
def steam(monkeypatch):
    """Faux serveur Steam : une réponse par service, ou une exception."""
    appels = []
    reponses = {
        "GetSchemaForGame": {"game": {"availableGameStats": {"achievements": SCHEMA}}},
        "GetPlayerAchievements": {"playerstats": {"success": True, "achievements": [{"apiname": "B", "achieved": 1}]}},
        "GetGameAchievements": {"response": {"achievements": [{"internal_name": "A", "localized_desc": "Autre"},
                                                              {"internal_name": "B", "localized_desc": "Le secret"}]}},
    }

    def get(url, params, timeout):
        service = url.split("/")[4]
        appels.append((service, params))
        contenu = reponses[service]
        if isinstance(contenu, Exception):
            raise contenu
        r = requests.Response()
        r.status_code = 200
        r.json = lambda: contenu
        return r

    monkeypatch.setattr(steam_manager.requests, "get", get)
    return reponses, appels


def test_description_dun_succes_cache(steam):
    items = steam_manager.get_game_achievements("cle", "id", 1)
    assert [(i["desc"], i["hidden"], i["done"]) for i in items] == [("Du schéma", False, False), ("Le secret", True, True)]
    service, params = steam[1][-1]
    assert service == "GetGameAchievements" and "key" not in params


@pytest.mark.parametrize("panne", [requests.ConnectionError(), {}, {"response": {}}, {"response": {"achievements": [{}]}}])
def test_succes_affiches_sans_les_descriptions_cachees(steam, panne):
    steam[0]["GetGameAchievements"] = panne
    assert [i["desc"] for i in steam_manager.get_game_achievements("cle", "id", 1)] == ["Du schéma", ""]


def test_pas_dappel_en_trop_si_tout_est_decrit(steam):
    steam[0]["GetSchemaForGame"] = {"game": {"availableGameStats": {"achievements": SCHEMA[:1]}}}
    steam_manager.get_game_achievements("cle", "id", 1)
    assert "GetGameAchievements" not in [service for service, _ in steam[1]]


# ── Sans clé ─────────────────────────────────────────────────────────────────

PUBLIC = [{"internal_name": "A", "localized_name": "Visible", "localized_desc": "Facile", "icon": "a.jpg", "icon_gray": "b.jpg", "hidden": False},
          {"internal_name": "B", "localized_name": "Caché", "localized_desc": "Le secret", "hidden": True},
          {"internal_name": "C", "localized_name": "Retiré du jeu", "archived": True}]


def test_succes_sans_cle(steam):
    steam[0]["GetGameAchievements"] = {"response": {"achievements": PUBLIC}}
    items, note = steam_manager.load_achievements("", "", 1)
    assert [(i["name"], i["desc"], i["hidden"], i["icon"], i["done"]) for i in items] == [
        ("Visible", "Facile", False, "a.jpg", False), ("Caché", "Le secret", True, "", False)]
    assert "Coche tes succès toi-même" in note
    assert [service for service, _ in steam[1]] == ["GetGameAchievements"]


def test_actualiser_garde_les_succes_coches_a_la_main(steam):
    steam[0]["GetGameAchievements"] = {"response": {"achievements": PUBLIC}}
    items, _ = steam_manager.load_achievements("", "", 1, [{"name": "Visible", "done": True}, {"name": "Caché", "done": False}])
    assert [i["done"] for i in items] == [True, False]


def test_profil_prive_la_liste_saffiche_quand_meme(steam):
    steam[0]["GetGameAchievements"] = {"response": {"achievements": PUBLIC}}
    steam[0]["GetPlayerAchievements"] = {"playerstats": {"success": False, "error": "Profile is not public"}}
    items, note = steam_manager.load_achievements("cle", "id", 1, [{"name": "Caché", "done": True}])
    assert [i["done"] for i in items] == [False, True] and "Profile is not public" in note


def test_avec_la_cle_cest_steam_qui_decide(steam):
    items, note = steam_manager.load_achievements("cle", "id", 1, [{"name": "Visible", "done": True}])
    assert [i["done"] for i in items] == [False, True] and note == ""


def test_recherche_dun_jeu(monkeypatch):
    demandes = []

    def get(url, params, timeout):
        demandes.append(params["term"])
        r = requests.Response()
        r.status_code = 200
        r.json = lambda: {"items": [{"type": "app", "name": "Hades", "id": 1145360}, {"type": "sub", "name": "Lot", "id": 5},
                                    {"type": "app", "name": "Hades Original Soundtrack", "id": 1206340}]}
        return r
    monkeypatch.setattr(steam_manager.requests, "get", get)
    assert steam_manager.search_games(" hades ") == [{"appid": 1145360, "name": "Hades"}]
    assert steam_manager.search_games("h") == [] and demandes == ["hades"]


def test_recherche_en_panne(monkeypatch):
    def get(*args, **kwargs):
        raise requests.ConnectionError()
    monkeypatch.setattr(steam_manager.requests, "get", get)
    with pytest.raises(steam_manager.SteamAPIError):
        steam_manager.search_games("hades")
