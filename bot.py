"""
Bot Twitch de RoadMaper.

Lancement : python bot.py (ou depuis le dashboard, onglet Paramètres).

La liste des commandes, leur description et leur délai sont dans
modules/settings_manager.py (COMMANDS) ; le streamer peut les renommer et les
activer ou non depuis le dashboard.
"""

import asyncio
import logging
import os
import re
import sys
import threading
import time

from twitchio.errors import AuthenticationError
from twitchio.ext import commands

import config
from modules import alerts, career_manager as career
from modules import chrono, game_manager, live_state, run_formatter, run_service, twitch_api
from modules.death_counter import DeathCounter
from modules.errors import UserError
from modules.run_model import clamp, go_to_new_step, new_attempt, next_is_open, request_nightmare
from modules.settings_manager import COMMANDS, command_name, find_command, find_custom, load_settings, viewer_commands
from modules.timer_manager import TimerManager

logger = logging.getLogger(__name__)

CATEGORY_INTERVAL = 30  # secondes entre deux lectures de la catégorie Twitch
REFUSAL_COOLDOWN = 30  # secondes entre deux « réservée aux modérateurs »
MAX_OFFLINE = 40  # secondes hors du chat avant de repartir de zéro

# Anciennes commandes à un seul compteur, gardées pour les habitudes prises.
# Ignorées quand le run n'a pas ce compteur.
COUNTER_SHORTCUTS = {
    "addboss": "boss",
    "addartefact": "artefacts",
    "addlife": "life_shards",
    "addwrath": "wrath_shards",
}


def is_mod(ctx: commands.Context) -> bool:
    """Broadcaster ou modérateur."""
    return ctx.author.is_mod or ctx.author.name.lower() == ctx.channel.name.lower()


class StreamBot(commands.Bot):
    def __init__(self, token: str, channel: str):
        super().__init__(token=token, prefix="!", initial_channels=[channel])
        self.channel_name = channel
        self.timer = TimerManager()
        self.deaths = DeathCounter()
        self._last_use: dict[str, float] = {}
        self._tasks: list[asyncio.Task] = []
        self._trouble = {}  # à montrer dans le dashboard, même si le chat marche encore
        self.check(self._is_allowed)

    def is_online(self) -> bool:
        return bool(self._tasks) and self._connection.is_alive

    # ─── Cycle de vie ────────────────────────────────────────────────────────

    async def event_ready(self):
        logger.info(f"✅ Bot connecté en tant que {self.nick} sur #{self.channel_name}")
        self.timer.resume_if_needed()
        # event_ready est rappelé à chaque reconnexion : ne pas empiler les tâches.
        if not self._tasks:
            self._tasks = [asyncio.create_task(self._signal_presence()), asyncio.create_task(self._watch_category())]

    async def event_error(self, error: Exception, data: str | None = None):
        # twitchio l'écrit dans la console, qui n'existe pas quand le dashboard
        # lance le bot : l'erreur passerait inaperçue.
        logger.error("⚠️ Erreur inattendue du bot", exc_info=error)

    async def event_channel_join_failure(self, channel: str):
        # twitchio continue sans la chaîne : le bot semblerait connecté, mais sourd.
        quit_bot(f"Le bot n'arrive pas à entrer dans le chat de « {channel} ».")

    # Ne pas l'appeler _heartbeat : twitchio range un nombre sous ce nom.
    async def _signal_presence(self):
        """Dit au dashboard que le bot est là, et s'il est relié au chat."""
        while True:
            try:
                live_state.bot_heartbeat(connected=self._connection.is_alive, login=self.nick, **self._trouble)
            except OSError as e:
                logger.warning(f"⚠️ État du bot non enregistré : {e}")
            await asyncio.sleep(live_state.HEARTBEAT_SECONDS)

    async def _watch_category(self):
        """Suit la catégorie Twitch pour charger le bon run tout seul. Garde
        aussi le jeton à jour : il ne dure que 4 h, moins qu'un long live."""
        while True:
            try:
                category = await asyncio.to_thread(twitch_api.channel_category, self.channel_name)
                if live_state.on_category(category):
                    self.deaths.refresh_display()
                token = await asyncio.to_thread(twitch_api.access_token)
                self._connection._token = self._http.token = token
                self._trouble = {}
            except twitch_api.TwitchAccountError as e:
                # Le chat marche encore, jusqu'à la prochaine coupure : on prévient
                # sans arrêter le bot en plein live.
                self._trouble = {"error": str(e), "fix": e.fix}
                logger.warning(f"⚠️ Compte Twitch : {e}")
            except (UserError, TimeoutError) as e:
                logger.warning(f"⚠️ Catégorie Twitch non lue : {e}")
            except Exception:
                logger.exception("⚠️ Erreur inattendue en lisant la catégorie Twitch")
            await asyncio.sleep(CATEGORY_INTERVAL)

    async def event_message(self, message):
        if message.echo:
            return
        await self.handle_commands(message)

    async def get_context(self, message, *, cls=None):
        """Trouve la commande par le nom choisi dans Paramètres, relu à chaque
        message : renommer une commande marche sans relancer le bot. twitchio, lui,
        ne connaît que nos clés, fixées dans le code."""
        context = await super().get_context(message, cls=cls)
        if context.prefix:
            text = message.content
            if "reply-parent-msg-id" in message.tags:
                text = text.partition(" ")[2]  # une réponse commence par @pseudo
            words = text[len(context.prefix):].split(maxsplit=1)
            context.command = self._find(words[0]) if words else None
            context.is_valid = context.command is not None
        return context

    def _find(self, word: str) -> commands.Command | None:
        key = find_command(word)
        if key is None and (custom := find_custom(word)):
            command = commands.Command(custom["names"][0], self._custom_reply)
            command.custom = custom
            return command
        if key is None and word in COUNTER_SHORTCUTS:
            data = game_manager.load_game(live_state.current_file())
            if data and COUNTER_SHORTCUTS[word] in data["collectibles"]:
                key = word
        return self.commands.get(key)

    async def event_command_complete(self, ctx: commands.Context):
        """Lance l'image et le son de la commande. twitchio n'appelle cette méthode que
        si elle a réussi : une commande refusée ne montre rien sur le stream."""
        alert = self._options(ctx.command)[2].get("alert")
        if not alert or getattr(ctx, "without_alert", False):
            return
        try:
            alerts.push(alert, self._fill(alert["text"], ctx))
        except OSError as e:  # TimeoutError compris : la commande, elle, a déjà répondu
            logger.warning(f"⚠️ Alerte non envoyée à OBS : {e}")

    async def event_command_error(self, ctx: commands.Context, error: Exception):
        # Commande d'un autre bot, désactivée, ou encore en délai : silence.
        if isinstance(error, (commands.CommandNotFound, commands.CheckFailure)):
            return
        original = getattr(error, "original", error)
        if isinstance(original, UserError):
            await ctx.send(f"❌ @{ctx.author.name} {original}")
            return
        name = ctx.command.name if ctx.command else "?"
        if isinstance(original, TimeoutError):
            logger.warning(f"⚠️ Verrou occupé lors de !{name} : {original}")
            await ctx.send(f"❌ @{ctx.author.name} Fichier momentanément occupé, réessaie dans quelques secondes.")
            return
        logger.error(f"⚠️ Erreur non gérée dans !{name} : {original!r}", exc_info=original)
        await ctx.send(f"❌ @{ctx.author.name} Une erreur est survenue, réessaie plus tard.")

    # ─── Droits et délais ────────────────────────────────────────────────────

    async def _is_allowed(self, ctx: commands.Context) -> bool:
        """Contrôle passé avant chaque commande : activée ? autorisée ? délai
        écoulé ? Enregistré comme « check » de twitchio, seul mécanisme qui
        empêche vraiment l'exécution (une erreur dans global_before_invoke est
        loguée, mais la commande s'exécute quand même)."""
        name, mod_only, options = self._options(ctx.command)
        if not options["enabled"]:
            raise commands.CheckFailure(f"!{name} désactivée")
        if is_mod(ctx):
            if mod_only:
                logger.info(f"🔧 {ctx.message.content[:80]} (par {ctx.author.name})")
            return True
        if mod_only:
            # Le refus aussi a un délai : sinon un viewer ferait parler le bot en boucle.
            self._check_cooldown(f"refus {name}", REFUSAL_COOLDOWN)
            raise UserError("Cette commande est réservée aux modérateurs.")
        self._check_cooldown(name, options["cooldown"])
        return True

    @staticmethod
    def _options(command: commands.Command) -> tuple[str, bool, dict]:
        """Nom interne d'une commande, si elle est réservée aux modérateurs, et ses réglages."""
        if custom := getattr(command, "custom", None):
            # Préfixe : son nom peut être celui d'une de nos clés, qui a son propre délai.
            return f"perso {command.name}", custom["mod"], custom
        name = "add" if command.name in COUNTER_SHORTCUTS else command.name
        return name, COMMANDS[name][1], load_settings()["chat"]["commands"][name]

    def _check_cooldown(self, key: str, seconds: int):
        now = time.monotonic()
        if now - self._last_use.get(key, float("-inf")) < seconds:
            raise commands.CheckFailure(f"{key} : délai non écoulé")
        self._last_use[key] = now

    # ─── Aides ───────────────────────────────────────────────────────────────

    @staticmethod
    async def say(ctx: commands.Context, text: str):
        for part in run_formatter.split_message(text):
            await ctx.send(part)

    @staticmethod
    def current() -> tuple[str, dict]:
        """Run en cours, relu à chaque commande pour suivre le dashboard."""
        filename = live_state.current_file()
        data = game_manager.load_game(filename)
        if data is None:
            raise UserError("Aucun run en cours.")
        return filename, data

    @staticmethod
    def args(ctx: commands.Context) -> list[str]:
        return ctx.message.content.split()[1:]

    def _fill(self, text: str, ctx: commands.Context) -> str:
        """Remplace {pseudo}, {jeu} et {morts} dans un texte du streamer. Un seul
        passage : un nom de jeu qui contiendrait {pseudo} n'est pas remplacé à son tour."""
        data = game_manager.load_game(live_state.current_file())
        values = {"pseudo": ctx.author.name, "jeu": data["game"] if data else "aucun jeu", "morts": self.deaths.count}
        return re.sub(r"\{(pseudo|jeu|morts)\}", lambda m: str(values[m[1]]), text)

    async def _custom_reply(self, ctx: commands.Context):
        # Sans réponse, la commande ne fait que montrer son image et jouer son son.
        if ctx.command.custom["reply"]:
            await self.say(ctx, self._fill(ctx.command.custom["reply"], ctx))

    # ─── Commandes pour tous ─────────────────────────────────────────────────

    @commands.command(name="commandes")
    async def commandes_cmd(self, ctx: commands.Context):
        names = viewer_commands()
        await self.say(ctx, f"📋 Commandes : {', '.join(names)}" if names else "📋 Aucune commande pour l'instant.")

    @commands.command(name="run")
    async def run_cmd(self, ctx: commands.Context):
        _, data = self.current()
        await self.say(ctx, run_formatter.format_run(data, self.deaths.count))

    @commands.command(name="objectif")
    async def objectif_cmd(self, ctx: commands.Context):
        _, data = self.current()
        await self.say(ctx, f"🎯 {data['game']} : {run_formatter.format_objectifs(data['objectifs'])}")

    @commands.command(name="step")
    async def step_cmd(self, ctx: commands.Context):
        _, data = self.current()
        await self.say(ctx, run_formatter.format_step(data))

    @commands.command(name="boss")
    async def boss_cmd(self, ctx: commands.Context):
        _, data = self.current()
        if "boss" not in data["collectibles"]:
            raise UserError("Pas de compteur de boss sur ce run.")
        await self.say(ctx, run_formatter.format_counters({"collectibles": {"boss": data["collectibles"]["boss"]}}))

    @commands.command(name="progress")
    async def progress_cmd(self, ctx: commands.Context):
        _, data = self.current()
        if not data["collectibles"]:
            raise UserError("Pas de compteur sur ce run.")
        await self.say(ctx, f"📊 {data['game']} | {run_formatter.format_counters(data)}")

    @commands.command(name="succes")
    async def succes_cmd(self, ctx: commands.Context):
        _, data = self.current()
        p = run_formatter.compute_steam_progress(data)
        if not p["total"]:
            raise UserError("Pas de succès Steam sur ce run.")
        await self.say(ctx, f"🏆 {data['game']} : {p['done']}/{p['total']} succès ({p['pct']} %)")

    @commands.command(name="chrono")
    async def chrono_cmd(self, ctx: commands.Context):
        _, data = self.current()
        if not data["modules"]["chrono"]:
            raise UserError("Pas de chrono sur ce run.")
        await self.say(ctx, run_formatter.format_chrono(data))

    @commands.command(name="carriere")
    async def carriere_cmd(self, ctx: commands.Context):
        await self.say(ctx, career.format_carriere(career.get_career(), load_settings()["channel_name"]))

    @commands.command(name="legacy")
    async def legacy_cmd(self, ctx: commands.Context):
        await self.say(ctx, career.format_legacy(career.get_legacy(), load_settings()["channel_name"]))

    @commands.command(name="roadmap")
    async def roadmap_cmd(self, ctx: commands.Context):
        await self.say(ctx, career.format_roadmap(career.get_roadmap(), load_settings()["channel_name"]))

    @commands.command(name="norage")
    async def norage_cmd(self, ctx: commands.Context):
        options = load_settings()["chat"]["norage"]
        added = self.timer.add_time(options["minutes"] * 60, options["max_minutes"] * 60)
        left = self.timer.remaining_seconds // 60
        if added:
            await ctx.send(f"⏳ @{ctx.author.name} a prolongé le timer ! Temps restant : {left} min")
        else:
            ctx.without_alert = True  # rien n'a été ajouté
            await ctx.send(f"⏳ @{ctx.author.name} Le timer est déjà au maximum ({left} min).")

    @commands.command(name="nightmare")
    async def nightmare_cmd(self, ctx: commands.Context):
        """Transmet la demande au dashboard. Muet si le mode est déjà actif ou
        demandé : la commande peut être répétée sans remplir le chat."""
        try:
            filename, _ = self.current()
            with game_manager.edit_game(filename, played=False) as data:
                new = request_nightmare(data, ctx.author.name)
        except UserError:
            # Pas de run, ou run terminé : l'expliquer une fois suffit.
            self._check_cooldown("refus nightmare", REFUSAL_COOLDOWN)
            raise
        if not new:
            ctx.without_alert = True
            return
        label = load_settings()["chat"]["nightmare"]["label"]
        await ctx.send(f"😈 @{ctx.author.name} demande le mode {label} !")

    # ─── Commandes des modérateurs ───────────────────────────────────────────

    @commands.command(name="death")
    async def death_cmd(self, ctx: commands.Context):
        await ctx.send(f"💀 Morts : {self.deaths.increment()}")

    @commands.command(name="deathreset")
    async def deathreset_cmd(self, ctx: commands.Context):
        self.deaths.reset()
        await ctx.send("💀 Compteur de morts remis à zéro.")

    @commands.command(name="timerreset")
    async def timerreset_cmd(self, ctx: commands.Context):
        self.timer.reset()
        await ctx.send("⏳ Timer remis à zéro.")

    @commands.command(name="add")
    async def add_cmd(self, ctx: commands.Context):
        """!add <compteur> [nombre] : le compteur se désigne par son nom."""
        args = self.args(ctx)
        amount = int(args.pop()) if len(args) > 1 and args[-1].lstrip("-").isdigit() else 1
        await self._add(ctx, " ".join(args), amount)

    async def _add(self, ctx: commands.Context, wanted: str, amount: int):
        filename, data = self.current()
        key = game_manager.slugify(wanted)
        if key not in data["collectibles"]:
            names = ", ".join(data["collectibles"]) or "aucun"
            raise UserError(f"Compteur inconnu. Compteurs de ce run : {names}.")
        with game_manager.edit_game(filename) as data:
            c = data["collectibles"][key]
            c["current"] = clamp(c.get("current", 0) + amount, 0, c.get("total", 0))
        await self.say(ctx, run_formatter.format_counters({"collectibles": {key: c}}))

    @commands.command(name="addboss")
    async def addboss_cmd(self, ctx: commands.Context):
        await self._add(ctx, COUNTER_SHORTCUTS["addboss"], 1)

    @commands.command(name="addartefact")
    async def addartefact_cmd(self, ctx: commands.Context):
        await self._add(ctx, COUNTER_SHORTCUTS["addartefact"], 1)

    @commands.command(name="addlife")
    async def addlife_cmd(self, ctx: commands.Context):
        await self._add(ctx, COUNTER_SHORTCUTS["addlife"], 1)

    @commands.command(name="addwrath")
    async def addwrath_cmd(self, ctx: commands.Context):
        await self._add(ctx, COUNTER_SHORTCUTS["addwrath"], 1)

    @commands.command(name="next")
    async def next_cmd(self, ctx: commands.Context):
        """!next, ou !next <nom> au bout du parcours pour ajouter l'étape suivante."""
        filename, _ = self.current()
        # Certains tchats ajoutent un caractère invisible pour envoyer deux fois le
        # même message : ce n'est pas un nom d'étape.
        name = "".join(c for c in " ".join(self.args(ctx)) if c.isprintable()).strip()
        with game_manager.edit_game(filename) as data:
            if data["modules"]["chrono"]:
                raise UserError(f"Ce run a un chrono : utilise {command_name('split')}.")
            if name and next_is_open(data):
                go_to_new_step(data, name)
            elif data["current_step"] < len(data["steps"]):
                data["current_step"] += 1
            elif next_is_open(data):
                raise UserError(f"Le parcours s'arrête là. Écris {command_name('next')} suivi d'un nom pour ajouter une étape.")
            else:
                raise UserError("Le parcours est déjà terminé.")
        await self.say(ctx, run_formatter.format_step(data))

    @commands.command(name="split")
    async def split_cmd(self, ctx: commands.Context):
        filename, _ = self.current()
        with game_manager.edit_game(filename) as data:
            chrono.apply(data, "split")
        await self.say(ctx, run_formatter.format_chrono(data))

    @commands.command(name="essai")
    async def essai_cmd(self, ctx: commands.Context):
        filename, _ = self.current()
        with game_manager.edit_game(filename) as data:
            if not data["modules"]["attempts"]:
                raise UserError("Les essais ne sont pas comptés sur ce run.")
            if data["modules"]["chrono"]:
                raise UserError("Sur un speedrun, un essai commence quand on lance le chrono.")
            new_attempt(data)
        await ctx.send(f"🔁 Essai n° {data['attempts']['count']}, c'est reparti !")

    @commands.command(name="finishrun")
    async def finishrun_cmd(self, ctx: commands.Context):
        """!finishrun, ou !finishrun <type> <sessions> <JJ/MM/AAAA> pour
        préciser ce que le run ne sait pas déjà."""
        filename, _ = self.current()
        args = self.args(ctx)
        extra = {}
        if args:
            if len(args) != 3 or not args[1].isdigit():
                name = command_name("finishrun")
                raise UserError(f"Écris {name} tout seul, ou {name} 100% 12 01/07/2026.")
            extra = {"completion": args[0], "sessions": int(args[1]), "started": args[2]}
        run = run_service.finish_run(filename, self.deaths.get(filename), **extra)
        await ctx.send(f"🏆 Run terminé ! {run['game']} ({run['completion']}) | "
                       f"💀 {run['deaths']} morts | 🎮 {run['sessions']} sessions")


def stop_with_dashboard():
    """Bloque jusqu'à la disparition du dashboard qui a lancé ce bot, puis
    l'arrête (voir dashboard/bot_process.py)."""
    sys.stdin.buffer.read()
    logger.info("👋 Dashboard fermé : le bot s'arrête.")
    live_state.bot_stopped()
    os._exit(0)


def fail(message: str, fix: str = "") -> int:
    """Note la raison de l'arrêt et renvoie le code de sortie : le dashboard relance
    le bot, sauf si « fix » demande une action du streamer."""
    logger.error(f"❌ {message}")
    live_state.bot_failed(message, fix)
    return live_state.NO_RETRY if fix else 1


def quit_bot(message: str):
    """Arrête le bot tout de suite, depuis n'importe où."""
    os._exit(fail(message))


def watch_connection(bot: StreamBot):
    """Repart de zéro si le bot reste hors du chat. twitchio se reconnecte seul
    après une coupure nette, mais pas quand Twitch cesse de répondre (wifi perdu) :
    sa boucle s'arrête sur une erreur interne et le bot resterait sourd."""
    last_online = time.monotonic()
    while True:
        time.sleep(2)
        if bot.is_online():
            last_online = time.monotonic()
        elif time.monotonic() - last_online > MAX_OFFLINE:
            quit_bot("La connexion au chat est coupée.")


def main() -> int:
    channel = config.get("TWITCH_CHANNEL").lstrip("#")
    if not channel or not twitch_api.is_configured():
        return fail("Aucun compte Twitch connecté.", "compte")
    if live_state.bot_status()["running"]:
        logger.error("❌ Le bot tourne déjà : deux bots répondraient en double dans le chat.")
        return live_state.NO_RETRY

    try:
        token = twitch_api.access_token()
        account = twitch_api.account()
        # L'API exige l'identifiant de l'application qui a créé le jeton.
        if account["client_id"] != twitch_api.client_id():
            logger.warning("⚠️ TWITCH_CLIENT_ID ne correspond pas au jeton : corrigé dans le .env.")
            config.save({"TWITCH_CLIENT_ID": account["client_id"]})
        twitch_api.channel_category(channel)  # échoue si la chaîne n'existe pas
        asyncio.set_event_loop(asyncio.new_event_loop())
        bot = StreamBot(token, channel)
        threading.Thread(target=watch_connection, args=(bot,), daemon=True).start()
        bot.run()
    except twitch_api.TwitchAccountError as e:
        return fail(str(e), e.fix)
    except AuthenticationError:
        return fail("Twitch refuse la connexion du bot.", "compte")
    except UserError as e:
        return fail(str(e))
    except Exception:
        logger.exception("⚠️ Le bot s'est arrêté sur une erreur inattendue")
        return fail("Le bot a rencontré une erreur inattendue.")
    return 0


def run() -> int:
    if "--suit-le-dashboard" not in sys.argv:
        return main()
    threading.Thread(target=stop_with_dashboard, daemon=True).start()
    # Une fin normale planterait : Python ne sait pas fermer l'entrée standard
    # pendant que stop_with_dashboard y attend, et le code de sortie serait perdu.
    os._exit(main())


if __name__ == "__main__":
    sys.exit(run())
