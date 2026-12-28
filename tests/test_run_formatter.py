from modules import chrono
from modules.run_formatter import format_chrono, format_objectifs, format_run, format_step, split_message
from modules.run_model import new_run

ETAPES = [{"name": "Manoir"}, {"name": "Salle à manger", "type": "boss", "boss": "Jack Baker"}, {"name": "Fin", "type": "ending"}]


def test_sans_run():
    assert format_run(None, 0) == "❌ Aucun run en cours."


def test_run_histoire():
    data = new_run("Resident Evil 7", "histoire", steps=ETAPES)
    assert format_run(data, 12) == "🎮 Resident Evil 7 (Histoire) | 📍 Manoir | 📊 0 % | 💀 Morts : 12"


def test_etape_boss_puis_fin():
    data = new_run("Jeu", "histoire", steps=ETAPES)
    data["current_step"] = 1
    assert format_step(data) == "👹 Boss : Jack Baker (Salle à manger) | 📊 33 %"
    data["current_step"] = 2
    assert format_step(data) == "🏁 Fin du jeu : Fin"
    data["current_step"] = 3
    assert format_step(data) == "🏁 Parcours terminé"


def test_run_cent_pour_cent():
    data = new_run("DQ3", "cent", collectibles=[{"label": "Boss", "icon": "👹", "total": 22}],
                   checklist_items=[{"name": f"s{i}", "desc": "", "done": i < 5} for i in range(40)])
    data["collectibles"]["boss"].update(current=4, current_name="Vicar Amelia")
    msg = format_run(data, 0)
    assert "👹 Boss : 4/22 (prochain : Vicar Amelia)" in msg
    assert "🏆 Succès Steam : 5/40 (12 %)" in msg


def test_speedrun():
    data = new_run("Jeu", "speedrun", steps=ETAPES)
    chrono.apply(data, "start", 0)
    assert format_chrono(data, 65_000) == "⏱️ En cours : 1:05"
    assert "🔁 Essai n° 1" in format_run(data, 0)


def test_objectifs():
    assert format_objectifs([]) == "aucun objectif défini"
    assert format_objectifs([{"name": "A", "done": True}, {"name": "B", "done": False}]) == "1/2, prochain : B"
    assert format_objectifs([{"name": "A", "done": True}]) == "1/1 ✅ tous validés"


def test_decoupage_pour_la_limite_twitch():
    assert split_message("court") == ["court"]
    messages = split_message(" | ".join(["x" * 90] * 12))
    assert len(messages) == 3 and all(len(m) <= 500 for m in messages)
    assert all(len(m) <= 500 for m in split_message("y" * 1200))
    assert all(len(m) <= 500 for m in split_message(" | ".join(["z" * 90] * 60)))
