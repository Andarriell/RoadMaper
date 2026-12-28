"""Passe de vrais messages dans twitchio, sans réseau : ce sont ses mécanismes
de contrôle qui décident si une commande s'exécute."""

import asyncio
import types

import pytest

import bot as bot_module
from modules import game_manager, live_state, paths
from modules.settings_manager import COMMANDS, default_settings, load_settings, save_settings
from modules.storage import write_json


class FauxChat:
    def __init__(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.bot = bot_module.StreamBot("jeton", "machaine")
        self.bot._http.nick = "robot"
        self.sent = []

    def dit(self, content, author="viewer", mod=False):
        self.sent.clear()

        async def envoyer():
            channel = types.SimpleNamespace(name="machaine")
            message = types.SimpleNamespace(content=content, echo=False, tags={}, channel=channel,
                                            author=types.SimpleNamespace(name=author, is_mod=mod, _ws=None))
            context = await self.bot.get_context(message)

            async def send(text):
                self.sent.append(text)
            context.send = send
            await self.bot.invoke(context)
            await asyncio.sleep(0.02)  # laisse passer les événements d'erreur
        self.loop.run_until_complete(envoyer())
        return list(self.sent)


@pytest.fixture
def chat():
    return FauxChat()


@pytest.fixture
def anciens_reglages():
    """Fichier enregistré quand les noms des commandes étaient encore fixes."""
    reglages = default_settings()
    reglages["chat"] = {"commands": {key: {"enabled": True, "cooldown": cooldown} for key, (_, _, cooldown) in COMMANDS.items()},
                        "norage": {"minutes": 10, "max_minutes": 0}}
    write_json(paths.SETTINGS_FILE, reglages)


def test_toutes_les_commandes_sont_decrites(chat):
    assert set(chat.bot.commands) - set(bot_module.COUNTER_SHORTCUTS) == set(COMMANDS)


def test_aucune_methode_nest_ecrasee_par_twitchio(chat):
    # twitchio garde ses réglages sur le même objet : un nom en commun remplace
    # la méthode sans prévenir.
    methodes = {n for n in vars(bot_module.StreamBot) if not n.startswith("__")}
    assert not methodes & set(vars(chat.bot))


def test_une_fois_connecte_le_dashboard_le_sait(chat, creer, monkeypatch):
    fiche = creer()
    game_manager.activate(fiche)
    monkeypatch.setattr(bot_module.twitch_api, "channel_category", lambda chaine: "Resident Evil 7")
    monkeypatch.setattr(bot_module.twitch_api, "access_token", lambda: "jeton-neuf")
    monkeypatch.setattr(chat.bot._connection, "_websocket", types.SimpleNamespace(closed=False))

    async def demarrage():
        await chat.bot.event_ready()
        for _ in range(100):
            if live_state.bot_status()["connected"] and chat.bot._connection._token == "jeton-neuf":
                break
            await asyncio.sleep(0.02)
        encore_la = [not t.done() for t in chat.bot._tasks]
        for t in chat.bot._tasks:
            t.cancel()
        return encore_la

    assert asyncio.run(demarrage()) == [True, True]
    etat = live_state.bot_status()
    assert etat["connected"] and etat["login"] == "robot"
    assert live_state.load()["category"] == "Resident Evil 7"
    assert live_state.current_file() == fiche


def test_une_erreur_du_bot_arrive_dans_le_journal(chat, caplog):
    asyncio.run(chat.bot.event_error(TypeError("panne")))
    assert "panne" in caplog.text


def test_un_viewer_ne_peut_rien_modifier(chat, creer):
    f = creer(run_type="cent", collectibles=[{"label": "Boss", "total": 5}])
    live_state.set_current(f)
    avant = game_manager.load_game(f)
    for name in [n for n, (_, mod_only, _) in COMMANDS.items() if mod_only] + list(bot_module.COUNTER_SHORTCUTS):
        chat.dit(f"!{name} boss")
    assert game_manager.load_game(f) == avant
    assert chat.bot.deaths.count == 0


def test_le_refus_ne_se_repete_pas_en_boucle(chat):
    assert "réservée aux modérateurs" in chat.dit("!death")[0]
    assert chat.dit("!death") == []


def test_mod_et_broadcaster(chat, creer):
    f = creer(run_type="cent", collectibles=[{"label": "Boss", "icon": "👹", "total": 5}])
    live_state.set_current(f)
    assert chat.dit("!death", mod=True) == ["💀 Morts : 1"]
    assert chat.dit("!death", author="MaChaine") == ["💀 Morts : 2"]
    assert chat.dit("!addboss", mod=True) == ["👹 Boss : 1/5"]
    assert chat.dit("!add boss 3", mod=True) == ["👹 Boss : 4/5"]
    assert "Compteurs de ce run : boss" in chat.dit("!add nimporte", mod=True)[0]
    assert "Jack Baker" in chat.dit("!next", mod=True)[0]


def test_commande_inconnue_ou_desactivee_ignoree(chat):
    assert chat.dit("!so quelquun") == []
    save_settings({"chat": {"commands": {"roadmap": {"enabled": False}}}})
    assert chat.dit("!roadmap", mod=True) == []


def test_delai_pour_les_viewers_mais_pas_les_mods(chat):
    assert len(chat.dit("!roadmap")) == 1
    assert chat.dit("!roadmap") == []
    assert len(chat.dit("!roadmap", mod=True)) == 1


def test_une_installation_neuve_a_des_commandes_neutres(chat, creer):
    live_state.set_current(creer())
    commandes = load_settings()["chat"]["commands"]
    # Éteintes : les viewers y agissent sur le stream, au streamer de le vouloir.
    assert [chat.dit(mot) for mot in ("!timer", "!difficile", "!norage", "!nightmare", "!nm")] == [[]] * 5
    assert [chat.dit(mot, mod=True) for mot in ("!timerstop", "!timerreset")] == [[]] * 2
    save_settings({"chat": {"commands": {key: {"enabled": True} for key in ("norage", "nightmare", "timerreset")}}})
    assert "10 min" in chat.dit("!timer")[0]
    assert chat.dit("!difficile", author="alice") == ["😈 @alice demande le mode Difficile !"]
    assert chat.dit("!timerstop", mod=True) == ["⏳ Timer remis à zéro."]
    assert chat.dit("!norage") == chat.dit("!nm") == chat.dit("!timerreset", mod=True) == []
    assert [key for key, c in commandes.items() if not c["enabled"]] == ["norage", "nightmare", "timerreset"]


def test_une_mise_a_jour_garde_les_commandes_connues(chat, creer, anciens_reglages):
    live_state.set_current(creer())
    def verifier():
        reglages = load_settings()["chat"]
        assert reglages["commands"]["nightmare"]["names"] == ["nightmare", "nm"]
        assert all(c["enabled"] and key in c["names"] for key, c in reglages["commands"].items())
        assert (reglages["norage"]["label"], reglages["nightmare"]["label"]) == ("no rage", "Nightmare")
    verifier()
    save_settings({"channel_name": "Autre réglage"})  # le fichier passe au nouveau format
    verifier()
    assert len(chat.dit("!norage")) == 1 and chat.dit("!timer") == []


def test_renommer_une_commande_sans_relancer_le_bot(chat):
    save_settings({"chat": {"commands": {"death": {"names": ["!Mort", "rip"]}}}})
    assert chat.dit("!mort", mod=True) == ["💀 Morts : 1"]
    assert chat.dit("!RIP", mod=True) == ["💀 Morts : 2"]
    assert chat.dit("!death", mod=True) == []
    assert "réservée aux modérateurs" in chat.dit("!mort")[0]  # les droits suivent la commande
    assert chat.bot.deaths.count == 2


def test_les_messages_citent_le_nom_choisi(chat, creer):
    live_state.set_current(creer(run_type="speedrun"))
    save_settings({"chat": {"commands": {"split": {"names": ["valide"]}}}})
    assert "utilise !valide" in chat.dit("!next", mod=True)[0]


def test_raccourci_de_compteur_absent_ignore(chat, creer):
    live_state.set_current(creer())
    assert chat.dit("!addlife", mod=True) == chat.dit("!addlife") == []


def perso(*names, reply="Salut", **options):
    return {"names": list(names), "reply": reply, "mod": False, "cooldown": 10, "enabled": True, **options}


def test_commande_creee_par_le_streamer(chat, creer):
    save_settings({"chat": {"custom": [perso("discord", "serveur", reply="@{pseudo} joue à {jeu}, {morts} morts : {inconnu}")]}})
    assert chat.dit("!discord", author="alice") == ["@alice joue à aucun jeu, 0 morts : {inconnu}"]
    assert chat.dit("!discord") == []  # délai
    live_state.set_current(creer(game="{pseudo} le jeu"))
    chat.dit("!death", mod=True)
    assert chat.dit("!Serveur du texte", author="mod", mod=True) == ["@mod joue à {pseudo} le jeu, 1 morts : {inconnu}"]


def test_commande_creee_reservee_ou_eteinte(chat):
    save_settings({"chat": {"custom": [perso("staff", mod=True), perso("off", enabled=False)]}})
    assert "réservée aux modérateurs" in chat.dit("!staff")[0]
    assert chat.dit("!staff", mod=True) == ["Salut"]
    assert chat.dit("!off", mod=True) == []


def test_une_commande_creee_na_pas_le_delai_dune_autre(chat):
    # « norage » est la clé de !timer sur une installation neuve : le mot est libre.
    save_settings({"chat": {"commands": {"norage": {"enabled": True, "cooldown": 60}}, "custom": [perso("norage")]}})
    assert len(chat.dit("!timer")) == 1 and chat.dit("!norage") == ["Salut"]


def test_commande_supprimee(chat):
    save_settings({"chat": {"commands": {"roadmap": {"removed": True}, "add": {"removed": True}}}})
    assert chat.dit("!roadmap", mod=True) == chat.dit("!add boss", mod=True) == chat.dit("!addboss", mod=True) == []
    assert "!roadmap" not in chat.dit("!commandes")[0]
    save_settings({"chat": {"custom": [perso("roadmap")]}})
    assert chat.dit("!roadmap") == ["Salut"]


def test_liste_des_commandes(chat):
    save_settings({"chat": {"commands": {"roadmap": {"enabled": False}, "carriere": {"names": ["stats", "bilan"]}},
                            "custom": [perso("discord"), perso("staff", mod=True), perso("off", enabled=False)]}})
    assert chat.dit("!commandes") == ["📋 Commandes : !run, !objectif, !step, !boss, !progress, !succes, !chrono, !stats, !legacy, !discord"]


def test_point_dexclamation_seul(chat):
    assert chat.dit("!") == chat.dit("!   ") == chat.dit("bonjour") == []


def test_chaque_norage_compte_par_defaut(chat, anciens_reglages):
    """Un autre bot peut lancer un effet sur la même commande : en ignorer une
    désynchroniserait le timer de l'effet."""
    for i in range(1, 16):
        assert len(chat.dit("!norage", author=f"viewer{i % 2}")) == 1
    assert chat.bot.timer.remaining_seconds > 145 * 60


def test_norage_est_plafonne(chat, anciens_reglages):
    save_settings({"chat": {"norage": {"minutes": 10, "max_minutes": 15}, "commands": {"norage": {"cooldown": 0}}}})
    assert "10 min" in chat.dit("!norage")[0]
    assert "15 min" in chat.dit("!norage")[0] or "14 min" in chat.sent[0]
    chat.dit("!norage")
    assert chat.bot.timer.remaining_seconds <= 15 * 60
    chat.dit("!timerreset", mod=True)
    assert chat.bot.timer.remaining_seconds == 0


def test_nightmare_demande_puis_silence(chat, creer, anciens_reglages):
    f = creer()
    live_state.set_current(f)
    assert chat.dit("!nm", author="alice") == ["😈 @alice demande le mode Nightmare !"]
    assert chat.dit("!nightmare", author="bob") == []
    data = game_manager.load_game(f)
    assert data["nightmare"] == {"active": False, "by": "alice"}
    # Un viewer peut écrire hors live : ça ne doit pas compter comme une session.
    assert data["run"]["days"] == []


def test_nightmare_sans_run(chat, creer, anciens_reglages):
    assert "Aucun run en cours" in chat.dit("!nm")[0]
    assert chat.dit("!nm") == []  # l'erreur ne se répète pas en boucle


def test_nightmare_run_termine(chat, creer, anciens_reglages):
    live_state.set_current(creer())
    chat.dit("!finishrun", mod=True)
    assert "terminé" in chat.dit("!nm")[0]
    assert chat.dit("!nightmare") == []


def test_run_suit_le_dashboard_sans_redemarrage(chat, creer):
    a, b = creer(), creer(game="Bloodborne")
    live_state.set_current(a)
    assert "Resident Evil 7" in chat.dit("!run", mod=True)[0]
    live_state.set_current(b)
    assert "Bloodborne" in chat.dit("!run", mod=True)[0]


def test_finishrun(chat, creer):
    live_state.set_current(creer())
    chat.dit("!death", mod=True)
    assert "1 morts" in chat.dit("!finishrun", mod=True)[0]
    assert "déjà terminé" in chat.dit("!finishrun", mod=True)[0]


def test_speedrun_depuis_le_chat(chat, creer):
    f = creer(run_type="speedrun")
    live_state.set_current(f)
    assert "Lance le chrono" in chat.dit("!split", mod=True)[0]
    from modules import chrono
    with game_manager.edit_game(f) as data:
        chrono.apply(data, "start")
    assert "En cours" in chat.dit("!split", mod=True)[0]


def test_next_construit_le_parcours(chat, creer):
    f = creer(steps=[])
    live_state.set_current(f)
    assert "suivi d'un nom" in chat.dit("!next", mod=True)[0]
    assert "Vieux moulin" in chat.dit("!next  Vieux   moulin", mod=True)[0]
    chat.dit("!next Crypte", mod=True)
    # Caractère invisible ajouté par certains tchats : ce n'est pas une étape.
    assert "terminé" in chat.dit("!next \U000e0000", mod=True)[0]
    d = game_manager.load_game(f)
    assert [s["name"] for s in d["steps"]] == ["Vieux moulin", "Crypte"] and d["current_step"] == 2
    chat.dit("!next Pirate")
    assert len(game_manager.load_game(f)["steps"]) == 2


def test_next_avec_un_nom_ne_saute_pas_une_etape_prevue(chat, creer):
    f = creer()  # Manoir, Jack Baker, Fin
    live_state.set_current(f)
    chat.dit("!next vite", mod=True)
    d = game_manager.load_game(f)
    assert len(d["steps"]) == 3 and d["current_step"] == 1
    chat.dit("!next Grenier", mod=True)
    d = game_manager.load_game(f)
    assert [s["name"] for s in d["steps"]] == ["Manoir", "Jack Baker", "Grenier", "Fin"] and d["current_step"] == 2
    chat.dit("!next", mod=True)
    chat.dit("!next", mod=True)
    assert "déjà terminé" in chat.dit("!next Encore", mod=True)[0]
