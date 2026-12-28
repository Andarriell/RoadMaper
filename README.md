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
- **Ton style** : huit thèmes au décor animé, puis tes couleurs, tes polices, ton
  logo.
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
choisis le type de run.

Pour les étapes, choisis **Étape**, **Boss** ou **Fin**, écris le nom et appuie sur
Entrée. Clique ensuite sur une étape pour la renommer, la décrire ou la supprimer,
et glisse sa poignée pour la déplacer. Tu peux aussi coller toute une liste, une
étape par ligne. Modifier le parcours en cours de run ne te fait pas perdre ta
place.

Pour un speedrun, la touche Espace valide une étape quand le dashboard est au
premier plan. Il n'y a pas de raccourci qui marche depuis le jeu : garde le
dashboard sur un second écran, ou laisse un modérateur taper `!split`.

### Exemples de fiches

Voici de vraies fiches, à reprendre si tu fais le même jeu. Copie la liste et colle-la
dans le champ des étapes : elles s'ajoutent toutes d'un coup. Clique ensuite sur les
boss pour les marquer **Boss**, et sur la dernière étape pour la marquer **Fin**.
Attention, les noms dévoilent l'histoire.

<details>
<summary><b>Resident Evil 7: Biohazard</b>, histoire, 19 étapes</summary>

```text
Maison d'invités
Combat contre Mia
Repas de famille
Garage
Maison principale
Salle de dissection
Vieille maison
Combat contre Marguerite
Retour maison principale
Zone de test
Combat final contre Jack
Choix du sérum
Bateau échoué
Souvenirs de Mia
Retour avec Ethan
Mines de sel
Retour maison d'invités
Boss final
Fin du jeu
```

**Boss** : Combat contre Mia ; Garage ; Salle de dissection ; Combat contre Marguerite ; Combat final contre Jack ; Boss final. **Fin** : Fin du jeu.

</details>

<details>
<summary><b>Bloodborne</b>, 100 %, 18 étapes</summary>

```text
Central Yharnam
Bête Clérical
Père Gascoigne
Quartier de la Cathédrale
Vicaire Amelia
Vieux Yharnam
Bête Assoiffée de Sang
Bois Interdits
Ombre de Yharnam
Byrgenwerth
Rom, l'Araignée Vide
Yahar'gul, le Village Caché
L'Unique Ressuscité
Cauchemar de Mensis
Micolash, Hôte du Cauchemar
Nourrice de Mergo
Gehrman, le Premier Chasseur
Fin du jeu
```

**Boss** : Bête Clérical ; Père Gascoigne ; Vicaire Amelia ; Bête Assoiffée de Sang ; Ombre de Yharnam ; Rom, l'Araignée Vide ; L'Unique Ressuscité ; Micolash, Hôte du Cauchemar ; Nourrice de Mergo ; Gehrman, le Premier Chasseur. **Fin** : Fin du jeu.

**Compteurs** : `Boss 22`.

</details>

<details>
<summary><b>Darksiders Warmastered Edition</b>, 100 %, 17 étapes</summary>

```text
Ville en ruines
Straga (1er combat)
Cathédrale du Crépuscule
Tiamat
Les Tréfonds
Le Ravageur
Les Terres de Cendres
Le Stygien
La Nef de Fer
Silitha
Le Trône Noir
Straga (revanche)
Jardin d'Éden
Éden ravagé
Uriel
Le Destructeur
Fin du jeu
```

**Boss** : Straga (1er combat) ; Tiamat ; Le Ravageur ; Le Stygien ; Silitha ; Straga (revanche) ; Uriel ; Le Destructeur. **Fin** : Fin du jeu.

**Compteurs** : `Artefacts 27`, `Fragments de vie 16`, `Fragments de courroux 20`.

</details>

<details>
<summary><b>BioShock Infinite</b>, libre, 15 étapes</summary>

```text
Welcome Center
Monument Island
Soldier's Field
Battleship Bay
Hall of Heroes
Emporia
Downtown Emporia
Comstock House
Finkton Docks
Shantytown
The Factory
Fraternal Order of the Raven
Hand of the Prophet
Return to Rapture
Fin du jeu
```

**Boss** : Hall of Heroes ; Hand of the Prophet. **Fin** : Fin du jeu.

</details>

<details>
<summary><b>Dragon Quest III HD-2D Remake</b>, 100 %, 20 étapes</summary>

```text
Départ d'Aliahan
Sanctuaire de la Promesse
Romaria — Roi d'un jour
Norvik — La malédiction du sommeil
Boss : Robbin' 'Ood
Boss : Déchireur du Néant
Boss : Robbin' 'Ood (revanche)
Obtenir le bateau
Boss : Orochi
Boss : Chiromancien
Boss : Les Feux Mourants
Boss : Troll de Manoza
Boss : Garboyle
Éveil de l'Éternel-Oiseau
Boss final : Baramos
Alefgard
Libérer Rubiss
L'Arc-en-Ciel
Fin de l'histoire principale
Post-game — 100%
```

**Boss** : les étapes dont le nom commence par « Boss », et Fin de l'histoire principale.

</details>

Un compteur s'écrit avec son nom puis son total, un par ligne.

## Mettre l'overlay dans OBS

La page **Overlay OBS** montre un aperçu, donne le lien à coller dans une source
Navigateur et les dimensions à saisir. Ce lien permet seulement de lire
l'overlay ; s'il a été vu en stream, crée-en un nouveau au même endroit.

Le fichier `death_count.txt` reste utilisable comme source texte.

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

| Streamer et modérateurs | Effet |
|---|---|
| `!death`, `!deathreset` | Compte une mort, remet à zéro |
| `!next` | Passe à l'étape suivante |
| `!split`, `!essai` | Valide une étape du speedrun, commence un nouvel essai |
| `!add boss` | Ajoute 1 à un compteur |
| `!finishrun` | Enregistre le run comme terminé |

### Avec WizeBot

RoadMaper ne joue pas de son. Si tu utilises aussi WizeBot, les deux bots peuvent
réagir à la même commande : RoadMaper fait l'action, WizeBot joue le son ou envoie
son message. Par exemple, pour un son à chaque mort :

1. Dans WizeBot, crée une commande personnalisée `!death` avec ton son.
2. Donne-lui les mêmes droits que dans RoadMaper : streamer et modérateurs.
3. Ne lui mets pas de délai : RoadMaper n'en a pas pour les modérateurs.

Pour une commande ouverte aux viewers, mets le même délai des deux côtés (celui de
RoadMaper est dans **Paramètres**) : sinon, l'un réagit sans l'autre.

Les commandes que tu crées seulement dans WizeBot ne gênent pas RoadMaper : il
ignore celles qu'il ne connaît pas.

## Tes données

Tout ce qui t'appartient est dans `userdata/` : copie ce dossier pour le
sauvegarder. Git l'ignore, donc une mise à jour ne l'écrase pas et rien n'est
publié. Il contient aussi l'accès à ton compte Twitch, et `.env` tes mots de
passe : ne les partage pas et ne les montre pas en stream.

Pour donner le bot à quelqu'un, envoie le lien de cette page, jamais ton dossier.
Le projet ne contient aucune fiche, seulement les [exemples](#exemples-de-fiches) de
cette page : chaque personne part d'une bibliothèque vide.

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
| `dashboard/static/js/decor.js` | Décors animés des thèmes |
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
