# RoadMaper

Un dashboard et un bot Twitch pour suivre tes runs en stream : où tu en es dans
le jeu, tes morts, ton chrono, tes succès. Tu cliques dans le dashboard, le chat
et l'overlay OBS suivent.

![La page En direct](docs/en-direct.png)

- **Cinq types de run** : histoire, 100 %, speedrun, défi, ou libre. Un même jeu
  peut en avoir plusieurs, chacun avec sa progression et ses morts.
- **Un chrono de speedrun** avec un temps par étape, l'écart avec ton record et le
  nombre d'essais.
- **Un overlay OBS** en bandeau ou en colonne, à ajouter en collant un lien.
- **Ton style** : six thèmes, puis tes couleurs, tes polices, ton logo.
- **Un bot** qui répond dans le chat et charge le bon run quand tu changes de
  catégorie sur Twitch.
- **Steam, si tu veux** : choix du jeu dans ta bibliothèque et import des succès.

![Les thèmes](docs/apparence.png)

## Installer sous Windows

1. Installe [Python](https://www.python.org/downloads/) 3.10 ou plus récent, en
   cochant **Add python.exe to PATH**.
2. Télécharge ce projet (**Code**, puis **Download ZIP**) et extrais-le.
3. Double-clique sur **`demarrer.bat`**.

Le dashboard s'ouvre dans ton navigateur et te guide : mot de passe, compte
Twitch, style, premier jeu. Garde la fenêtre noire ouverte pendant ton stream ; la
fermer arrête aussi le bot.

Pour le bot, clique sur **Se connecter avec Twitch** et accepte sur la page qui
s'ouvre : il rejoint ton chat tout seul, sans clé à copier.

### En logiciel, sans navigateur (en cours d'essai)

Double-clique sur **`construire_logiciel.bat`** : il fabrique
`dist\RoadMaper\RoadMaper.exe`, qui affiche le dashboard dans sa propre fenêtre et
marche sur un PC sans Python. Garde le dossier `RoadMaper` en entier.

Le logiciel range ses données à part, dans `%APPDATA%\RoadMaper`. Pour y retrouver
celles de la version navigateur : **Paramètres**, **Logiciel**, **Choisir le
dossier**. N'utilise ensuite que l'une des deux versions, sinon le bot répondrait
en double.

Il n'est pas signé : Windows peut afficher un avertissement au premier lancement.

### Sous Linux et macOS, ou à la main

```bash
git clone https://github.com/Andarriell/streamdash.git
cd streamdash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python start.py            # dashboard, navigateur et bot
```

`python dashboard/app.py` et `python bot.py` lancent l'un ou l'autre séparément.

## Ajouter un jeu

Dans **Jeux**, clique sur **Ajouter un jeu**, prends le nom proposé par Twitch et
choisis le type de run. Les étapes s'écrivent une par ligne :

```
Manoir des Baker
! Jack Baker
Vieille maison | Trouver la lanterne
> Fin
```

`!` marque un boss, `>` la fin, et `|` ajoute une description.

Pour un speedrun, la touche Espace valide une étape quand le dashboard est au
premier plan. Il n'y a pas de raccourci qui marche depuis le jeu : garde le
dashboard sur un second écran, ou laisse un modérateur taper `!split`.

## Mettre l'overlay dans OBS

La page **Overlay OBS** montre un aperçu, donne le lien à coller dans une source
Navigateur et les dimensions à saisir. Ce lien permet seulement de lire
l'overlay ; s'il a été vu en stream, crée-en un nouveau au même endroit.

Les fichiers `death_count.txt` et `timer.txt` restent utilisables comme sources
texte.

## Commandes du chat

Chacune se désactive dans **Paramètres**, et celles des viewers ont un délai réglable.

| Pour tous | Réponse |
|---|---|
| `!run` | Où en est le run |
| `!step` | L'étape en cours |
| `!objectif` | Les objectifs |
| `!boss`, `!progress` | Les compteurs |
| `!succes` | Les succès Steam |
| `!chrono` | Le temps du speedrun et le record |
| `!carriere`, `!legacy`, `!roadmap` | Stats de la chaîne, runs terminés, jeux prévus |
| `!norage` | Ajoute du temps au timer |
| `!nightmare` ou `!nm` | Demande la difficulté la plus dure |

`!nightmare` ne change rien tout seul : la demande s'affiche dans le dashboard, tu
changes la difficulté dans le jeu, puis tu cliques sur **C'est fait**. Un badge
reste alors dans l'overlay jusqu'à la fin du run.

Un autre bot, comme WizeBot, peut réagir aux mêmes commandes avec un son ou un
message. Donne-leur alors le même délai et les mêmes droits des deux côtés.

| Streamer et modérateurs | Effet |
|---|---|
| `!death`, `!deathreset` | Compte une mort, remet à zéro |
| `!next` | Passe à l'étape suivante |
| `!split`, `!essai` | Valide une étape du speedrun, commence un nouvel essai |
| `!add boss` | Ajoute 1 à un compteur |
| `!timerreset` | Remet le timer à zéro |
| `!finishrun` | Enregistre le run comme terminé |

## Tes données

Tout ce qui t'appartient est dans `userdata/` : copie ce dossier pour le
sauvegarder. Git l'ignore, donc une mise à jour ne l'écrase pas et rien n'est
publié. Il contient aussi l'accès à ton compte Twitch, et `.env` tes mots de
passe : ne les partage pas et ne les montre pas en stream.

Pour donner le bot à quelqu'un, envoie le lien de cette page, jamais ton dossier.
Le projet ne contient aucune fiche : chaque personne part d'une bibliothèque vide.

**Remettre la fiche à zéro**, sur la page En direct, efface la progression et les
morts d'un run mais garde tes étapes et tes compteurs. **Supprimer** l'enlève pour
de bon, depuis la page Jeux ou depuis la fiche. Dans les deux cas, une copie est
gardée dans `userdata/corbeille/`.

Le dashboard n'est accessible que depuis ton PC.

## Pour les développeurs

```bash
pip install -r requirements-dev.txt
python -m pytest
```

| Dossier | Rôle |
|---|---|
| `bot.py` | Commandes du chat |
| `logiciel.py`, `roadmaper.spec` | Fenêtre du logiciel Windows et sa fabrication |
| `dashboard/` | Serveur Flask et interface (modules JavaScript, sans étape de build) |
| `modules/run_model.py` | Types de run et champs modifiables |
| `modules/settings_manager.py` | Thèmes, sections, commandes et leurs délais |
| `modules/paths.py` | Emplacement de chaque fichier |

Le bot et le dashboard sont deux process qui partagent les fichiers de
`userdata/`, avec un verrou par fichier. `ROADMAPER_DATA=/un/dossier` lance une
instance isolée, sans toucher à tes données ni à ton `.env`.

`DEFAULT_CLIENT_ID`, dans `modules/twitch_api.py`, désigne l'application Twitch
« RoadMaper ». Si tu distribues ta propre version, remplace-le par le tien (type
de client « Public », aucun secret à fournir).

## Licence

[MIT](LICENSE)
