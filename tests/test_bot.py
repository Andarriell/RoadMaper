"""Passe de vrais messages dans twitchio, sans réseau : ce sont ses mécanismes
de contrôle qui décident si une commande s'exécute."""

import asyncio
import types

import pytest

import bot as bot_module
from modules import game_manager, live_state
from modules.settings_manager import COMMANDS, save_settings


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


def test_chaque_norage_compte_par_defaut(chat):
    """Un autre bot peut lancer un effet sur la même commande : en ignorer une
    désynchroniserait le timer de l'effet."""
    for i in range(1, 16):
        assert len(chat.dit("!norage", author=f"viewer{i % 2}")) == 1
    assert chat.bot.timer.remaining_seconds > 145 * 60


def test_norage_est_plafonne(chat):
    save_settings({"chat": {"norage": {"minutes": 10, "max_minutes": 15}, "commands": {"norage": {"cooldown": 0}}}})
    assert "10 min" in chat.dit("!norage")[0]
    assert "15 min" in chat.dit("!norage")[0] or "14 min" in chat.sent[0]
    chat.dit("!norage")
    assert chat.bot.timer.remaining_seconds <= 15 * 60
    chat.dit("!timerreset", mod=True)
    assert chat.bot.timer.remaining_seconds == 0


def test_nightmare_demande_puis_silence(chat, creer):
    f = creer()
    live_state.set_current(f)
    assert chat.dit("!nm", author="alice") == ["😈 @alice demande le mode Nightmare !"]
    assert chat.dit("!nightmare", author="bob") == []
    data = game_manager.load_game(f)
    assert data["nightmare"] == {"active": False, "by": "alice"}
    # Un viewer peut écrire hors live : ça ne doit pas compter comme une session.
    assert data["run"]["days"] == []


def test_nightmare_sans_run(chat, creer):
    assert "Aucun run en cours" in chat.dit("!nm")[0]
    assert chat.dit("!nm") == []  # l'erreur ne se répète pas en boucle


def test_nightmare_run_termine(chat, creer):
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
