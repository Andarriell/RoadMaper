import json
import os

import pytest

from modules import career_manager, chrono, game_manager, live_state, paths, run_service
from modules.errors import UserError
from modules.run_model import MODULES, RUN_TYPES, new_run, normalize, progress, update_field
from modules.storage import read_json, write_json


# ── Modèle ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("run_type", RUN_TYPES)
def test_chaque_type_active_ses_modules(run_type):
    data = new_run("Jeu", run_type)
    assert [m for m in MODULES if data["modules"][m]] == [m for m in MODULES if m in RUN_TYPES[run_type]["modules"]]


def test_un_ancien_fichier_reste_lisible():
    """Format d'avant les types de run : aucune conversion à lancer."""
    data = normalize({"game": "Bloodborne", "type": "bloodborne", "modules": {"death": True, "timer": True, "steps": True},
                      "steps": [{"name": "Yharnam", "type": "story"}], "current_step": 0,
                      "collectibles": {"boss": {"label": "Boss", "current": 4, "total": 22}}})
    assert data["run"]["type"] == "libre"
    assert data["modules"]["death"] and not data["modules"]["chrono"]
    assert data["collectibles"]["boss"]["current"] == 4


@pytest.mark.parametrize("field, value", [
    ("current_step", "abc"), ("current_step", True), ("steps", "x"), ("steps", [{"name": ""}]),
    ("steps", [{"name": "a", "type": "inconnu"}]), ("objectifs", [{"name": 3}]), ("game", "x"),
    ("run.type", "x"), ("modules.inconnu", True), ("cover", "https://exemple.com/a.jpg"),
    ("cover", "javascript:alert(1)"), ("collectibles.x.current", 1), ("__class__", 1), (None, 1), ("", 1),
])
def test_une_valeur_invalide_est_refusee(field, value):
    with pytest.raises(UserError):
        update_field(new_run("Jeu", "histoire"), field, value)


def test_compteurs_bornes():
    data = new_run("Jeu", "cent", collectibles=[{"label": "Cœurs d'or", "total": 3}])
    assert list(data["collectibles"]) == ["coeurs_d_or"]
    assert update_field(data, "collectibles.coeurs_d_or.current", 99) == 3
    assert update_field(data, "collectibles.coeurs_d_or.current", -5) == 0


def test_progression_selon_le_run():
    data = new_run("Jeu", "histoire", steps=[{"name": "a"}, {"name": "b"}])
    data["current_step"] = 1
    assert progress(data) == {"done": 1, "total": 2, "unit": "étapes", "pct": 50}
    assert progress(new_run("Jeu", "libre"))["pct"] == 0


# ── Modifier le parcours sans perdre sa place ────────────────────────────────

def parcours(position, noms="ABCD"):
    data = new_run("Jeu", "defi", steps=[{"name": n} for n in noms])
    data["current_step"] = data["attempts"]["best_step"] = position
    return data


def ranger(data, noms):
    """Enregistre le parcours dans cet ordre, comme le fait le dashboard : une
    étape connue garde son identifiant, les autres sont nouvelles."""
    connues = {s["name"]: s for s in data["steps"]}
    update_field(data, "steps", [connues.get(n, {"name": n}) for n in noms])
    assert [s["name"] for s in data["steps"]] == list(noms)
    assert len({s["id"] for s in data["steps"]}) == len(noms)
    assert data["attempts"]["best_step"] == data["current_step"]
    return data["steps"][data["current_step"]]["name"] if data["current_step"] < len(noms) else "terminé"


@pytest.mark.parametrize("position, noms, attendu", [
    (2, "XABCD", "C"),        # ajoutée avant
    (2, "ABXCD", "C"),        # ajoutée juste avant
    (2, "ABCXD", "C"),        # ajoutée après
    (2, "BCD", "C"),          # supprimée avant
    (2, "ABC", "C"),          # supprimée après
    (2, "ABD", "D"),          # l'étape en cours supprimée : la suivante prend la place
    (3, "ABC", "terminé"),    # la dernière, en cours, supprimée
    (2, "CABD", "C"),         # l'étape en cours déplacée
    (2, "BCAD", "C"),         # une étape déplacée par-dessus celle en cours
    (0, "XABCD", "X"),        # rien de franchi : on reste au début
    (0, "BACD", "B"),
    (4, "ABCDX", "X"),        # parcours terminé, on ajoute la suite
    (4, "XABCD", "terminé"),
    (4, "DABC", "terminé"),
    (2, "XYZ", "X"),          # tout remplacé
    (2, "", "terminé"),
])
def test_l_etape_en_cours_suit_son_etape(position, noms, attendu):
    assert ranger(parcours(position), noms) == attendu


def test_premiere_etape_d_un_parcours_vide():
    assert ranger(parcours(0, ""), "A") == "A"


def test_renommer_l_etape_en_cours_ne_la_quitte_pas():
    data = parcours(1)
    update_field(data, "steps", [{**s, "name": "Renommée"} if s["name"] == "B" else s for s in data["steps"]])
    assert data["steps"][data["current_step"]]["name"] == "Renommée"


def test_identifiants_d_etape_jamais_en_double():
    """Une liste envoyée à la main ne doit pas rendre deux étapes confondables."""
    data = parcours(0)
    for ids in ([1, 1, 1], [99, None, True], ["1", [1], {}]):
        update_field(data, "steps", [{"id": i, "name": "A"} for i in ids])
        assert len({s["id"] for s in data["steps"]}) == 3
    for ids in ([None, None], [2, 2], ["a", 1]):
        ancien = normalize({"game": "Jeu", "steps": [{"id": i, "name": "A", "type": "story"} for i in ids]})
        assert [s["id"] for s in ancien["steps"]] == [1, 2]


# ── Fichiers ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("name", ["../config.json", "..\\x.json", "a/b.json", "x.txt", "", None, "A.json"])
def test_nom_de_fichier_dangereux_refuse(name):
    assert game_manager.load_game(name) is None
    with pytest.raises(UserError):
        with game_manager.edit_game(name):
            pass


def test_plusieurs_runs_pour_un_meme_jeu(creer):
    a, b = creer(), creer(run_type="speedrun")
    c = creer(run_type="speedrun")
    assert len({a, b, c}) == 3
    live_state.set_current(a)
    assert game_manager.load_mapping() == {"Resident Evil 7": a}
    live_state.set_current(b)
    assert game_manager.load_mapping() == {"Resident Evil 7": b}


def test_activer_un_run_couvre_toutes_les_orthographes(creer):
    a, b = creer(), creer(run_type="speedrun")
    game_manager.link_category("Resident Evil 7: Biohazard", a)
    game_manager.link_category("Resident Evil 7 Biohazard", a)
    game_manager.activate(b)
    assert set(game_manager.load_mapping().values()) == {b}


def test_une_erreur_n_ecrit_rien(creer):
    f = creer()
    with pytest.raises(UserError):
        with game_manager.edit_game(f) as data:
            data["current_step"] = 2
            raise UserError("non")
    assert game_manager.load_game(f)["current_step"] == 0


def test_suppression_passe_par_la_corbeille(creer):
    f = creer()
    live_state.set_current(f)
    game_manager.delete_game(f)
    assert game_manager.load_game(f) is None and game_manager.load_mapping() == {}
    assert len(os.listdir(paths.TRASH_DIR)) == 1


def test_un_json_illisible_est_sauvegarde_avant_ecrasement():
    with open(paths.CAREER_FILE, "w", encoding="utf-8") as f:
        f.write('{"games_finished": 12,')
    career_manager.update_career("stream_hours", 5)
    with open(paths.CAREER_FILE + ".corrompu", encoding="utf-8") as f:
        assert "12" in f.read()


def test_ecriture_ratee_ne_detruit_pas_l_ancien_fichier(tmp_path):
    path = str(tmp_path / "x.json")
    write_json(path, {"a": 1})
    with pytest.raises(TypeError):
        write_json(path, {"a": object()})
    assert read_json(path) == {"a": 1}
    assert os.listdir(tmp_path) == ["x.json"]


# ── Run en cours ─────────────────────────────────────────────────────────────

def test_la_categorie_twitch_charge_le_bon_run(creer):
    re7, bb = creer(), creer(game="Bloodborne")
    game_manager.activate(re7), game_manager.activate(bb)
    live_state.on_category("Bloodborne")
    assert live_state.current_file() == bb
    live_state.on_category("Just Chatting")
    assert live_state.current_file() == bb
    live_state.on_category("Resident Evil 7")
    assert live_state.current_file() == re7


def test_un_choix_manuel_n_est_pas_annule(creer):
    re7, bb = creer(), creer(game="Bloodborne")
    game_manager.activate(bb)
    live_state.on_category("Bloodborne")
    live_state.set_current(re7)
    assert live_state.on_category("Bloodborne") is False
    assert live_state.current_file() == re7


def test_un_jeu_sans_fiche_ne_garde_pas_l_ancien_run(creer):
    live_state.set_current(creer())
    live_state.on_category("Fortnite")
    assert live_state.current_file() is None
    assert live_state.unknown_category() == "Fortnite"


# ── Chrono ───────────────────────────────────────────────────────────────────

def speedrun():
    return new_run("Jeu", "speedrun", steps=[{"name": "A"}, {"name": "B"}])


def jouer(data, *actions):
    for action, now in actions:
        chrono.apply(data, action, now)


def test_chrono_complet_et_record():
    data = speedrun()
    jouer(data, ("start", 0), ("split", 1000), ("split", 3000))
    c = data["chrono"]
    assert c["state"] == "finished" and c["best"]["total"] == 3000 and c["golds"] == [1000, 2000]
    assert data["current_step"] == 2 and data["attempts"]["count"] == 1
    jouer(data, ("reset", 0), ("start", 0), ("split", 1500), ("split", 3200))
    assert c["best"]["total"] == 3000 and c["golds"] == [1000, 1700]
    assert data["attempts"]["count"] == 2


def test_la_pause_ne_compte_pas():
    data = speedrun()
    jouer(data, ("start", 0), ("pause", 1000), ("resume", 9000), ("split", 9500))
    assert data["chrono"]["splits"] == [1500]


def test_annuler_la_derniere_etape_retablit_le_record():
    data = speedrun()
    jouer(data, ("start", 0), ("split", 1000), ("split", 2000), ("undo", 2500))
    c = data["chrono"]
    assert c["state"] == "running" and c["best"] is None and c["golds"] == []
    jouer(data, ("split", 5000))
    assert c["best"]["total"] == 5000


def test_actions_impossibles():
    data = speedrun()
    for action in ("split", "pause", "resume", "undo", "nimporte"):
        with pytest.raises(UserError):
            chrono.apply(data, action, 0)


def test_changer_le_parcours_garde_le_record_global():
    data = speedrun()
    jouer(data, ("start", 0), ("split", 1000), ("split", 3000), ("reset", 0))
    update_field(data, "steps", [{"name": "A"}, {"name": "Z"}])
    assert data["chrono"]["best"]["total"] == 3000
    assert data["chrono"]["golds"] == [] and data["chrono"]["best"]["splits"] == []


@pytest.mark.parametrize("modifier, gardes", [
    (lambda a, b: [{**a, "name": "Z"}, b], True),
    (lambda a, b: [a, b, {"name": "C"}], True),
    (lambda a, b: [b, a], False),
    (lambda a, b: [a], False),
    (lambda a, b: [a, {"name": "C"}, b], False),
])
def test_les_temps_restent_tant_qu_aucune_etape_n_est_decalee(modifier, gardes):
    data = speedrun()
    jouer(data, ("start", 0), ("split", 1000), ("split", 3000), ("reset", 0))
    update_field(data, "steps", modifier(*data["steps"]))
    c = data["chrono"]
    assert c["best"]["total"] == 3000
    assert (c["golds"], c["best"]["splits"]) == (([1000, 2000], [1000, 3000]) if gardes else ([], []))


def test_parcours_verrouille_pendant_le_chrono():
    data = speedrun()
    jouer(data, ("start", 0))
    with pytest.raises(UserError):
        update_field(data, "steps", data["steps"])
    update_field(data, "modules.chrono", False)
    update_field(data, "steps", data["steps"])


# ── Fin de run ───────────────────────────────────────────────────────────────

def test_terminer_un_run(creer):
    f = creer(run_type="cent")
    run = run_service.finish_run(f, deaths=12)
    assert (run["game"], run["completion"], run["deaths"]) == ("Resident Evil 7", "100 %", 12)
    assert run["sessions"] == 1 and career_manager.is_valid_date(run["started"])
    career = career_manager.get_career()
    assert (career["games_finished"], career["games_100"], career["total_deaths"]) == (1, 1, 12)
    with pytest.raises(UserError):
        run_service.finish_run(f, deaths=12)
    assert len(career_manager.get_legacy()["runs"]) == 1


def test_les_fichiers_ecrits_sont_du_json_valide(creer):
    with open(os.path.join(paths.GAMES_DIR, creer()), encoding="utf-8") as f:
        assert json.load(f)["game"] == "Resident Evil 7"
