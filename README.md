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
- **Les succès Steam**, avec leur image et leur description, sans compte à relier. Avec
  ta clé Steam, tu choisis aussi tes jeux dans ta bibliothèque et les succès débloqués
  se cochent tout seuls.

![Les thèmes](docs/apparence.png)

## Installer sous Windows

1. Télécharge **RoadMaper-Installation** depuis la
   [page des versions](https://github.com/Andarriell/RoadMaper/releases/latest).
2. Lance-le. Il s'installe pour ton compte Windows seulement, sans mot de passe
   administrateur.
3. RoadMaper s'ouvre et te guide : compte Twitch, style, premier jeu.

Le programme n'est pas signé (un certificat est payant) : Windows peut afficher
« Windows a protégé votre ordinateur ». Clique sur **Informations complémentaires**,
puis **Exécuter quand même**. Ne le télécharge que depuis cette page.

Pour le bot, clique sur **Se connecter avec Twitch** et accepte sur la page qui
s'ouvre : il rejoint ton chat tout seul, sans clé à copier. S'il perd la connexion, il
revient tout seul ; si tu dois faire quelque chose, RoadMaper te le dit en haut de
l'écran.

Garde RoadMaper ouvert pendant ton stream : le fermer arrête le bot et l'overlay.

**Mettre à jour** : RoadMaper te prévient quand une version sort. Clique sur **Mettre à
jour** : il la télécharge, vérifie que c'est bien le fichier publié ici, l'installe et se
rouvre. Tes fiches et tes réglages restent. Fais-le hors live : le bot et l'overlay
s'arrêtent pendant l'installation.

### Dans le navigateur, avec Python

1. Installe [Python](https://www.python.org/downloads/) 3.10 ou plus récent, en
   cochant **Add python.exe to PATH**.
2. Télécharge ce projet (**Code**, puis **Download ZIP**) et extrais-le.
3. Double-clique sur **`demarrer.bat`** et garde la fenêtre noire ouverte pendant ton
   stream.

N'utilise pas cette version et le logiciel en même temps : le bot répondrait en double.

### Sous Linux et macOS, ou à la main

```bash
git clone https://github.com/Andarriell/RoadMaper.git
cd RoadMaper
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

Tu ne connais pas le jeu ? Ne prépare rien : crée le run sans étape. La page **En
direct** te demande où tu vas, tu écris le nom et le parcours se dessine en jouant.
Dans le chat, un modérateur peut taper `!next` suivi du nom.

**Partager une fiche** : dans **Jeux**, **Partager** enregistre un fichier avec tes
étapes, tes compteurs et tes objectifs, sans ta progression. **Importer une fiche**
ajoute celle d'un autre streamer. Une fiche supprimée se retrouve dans **Corbeille**.

### Avec un seul écran

Dans **Paramètres**, **Raccourcis**, choisis des touches qui marchent depuis le jeu :
une mort de plus ou de moins, l'étape suivante, l'étape d'avant. Sur un speedrun,
« Étape suivante » lance le chrono puis valide chaque étape. Prends des touches que ton
jeu n'utilise pas : il ne les recevra plus tant que RoadMaper est ouvert. Si le jeu est
lancé en administrateur ou si son anti-triche bloque les raccourcis, un modérateur peut
taper `!death`, `!next` ou `!split` à ta place.

Dans la version navigateur, seule la page **En direct** a des touches : M pour une mort,
N pour l'étape suivante, Espace pour le chrono.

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

Un compteur a un nom et un total : pour `Boss 22`, écris Boss, puis 22 à côté.

## Mettre l'overlay dans OBS

La page **Overlay OBS** montre un aperçu, donne le lien à coller dans une source
Navigateur et les dimensions à saisir. Ce lien permet seulement de lire
l'overlay ; s'il a été vu en stream, crée-en un nouveau au même endroit.

L'image et le son des commandes passent par une deuxième source Navigateur, « Alertes ».
Son lien, ses dimensions et un exemple pour la placer sont plus bas sur la même page.

Le fichier `death_count.txt` reste utilisable comme source texte.

## Commandes du chat

Voici les mots de départ. Dans la page **Commandes**, tu peux changer chaque mot, en
mettre plusieurs pour la même commande, la désactiver, et régler le délai de celles des
viewers. La croix au bout de la ligne supprime une commande ; tu peux la remettre en bas de
la page. Tout s'applique aussitôt, sans relancer le bot.

| Pour tous | Réponse |
|---|---|
| `!run` | Où en est le run |
| `!step` | L'étape en cours |
| `!objectif` | Les objectifs |
| `!boss`, `!progress` | Les compteurs |
| `!succes` | Les succès Steam |
| `!chrono` | Le temps du speedrun et le record |
| `!carriere`, `!legacy`, `!roadmap` | Stats de la chaîne, runs terminés, jeux prévus |
| `!commandes` | La liste de ce que les viewers peuvent taper |

| Streamer et modérateurs | Effet |
|---|---|
| `!death`, `!deathreset` | Compte une mort, remet à zéro |
| `!next` | Passe à l'étape suivante ; `!next Nom` en ajoute une au bout du parcours |
| `!split`, `!essai` | Valide une étape du speedrun, commence un nouvel essai |
| `!add boss` | Ajoute 1 à un compteur |
| `!finishrun` | Enregistre le run comme terminé |

Trois commandes sont éteintes au départ, car les viewers y agissent sur ton stream :

| À activer si tu veux | Effet |
|---|---|
| `!timer` | Un viewer ajoute du temps à un compte à rebours affiché dans l'overlay |
| `!timerstop` | Remet ce compte à rebours à zéro (streamer et modérateurs) |
| `!difficile` | Un viewer te demande de passer à la difficulté la plus dure du jeu |

Tu choisis aussi les minutes ajoutées, le texte du compte à rebours et le nom du mode.
Pour voir le compte à rebours, coche **Timer** dans la page **Overlay OBS**.

### Tes propres commandes

Dans la page **Commandes**, le bouton **Nouvelle commande** fait répondre au bot le texte
de ton choix, par exemple `!discord` avec le lien de ton serveur. Tu choisis qui peut
l'utiliser et son délai. Dans la réponse, `{pseudo}`, `{jeu}` et `{morts}` sont remplacés
par le pseudo du viewer, le jeu en cours et le nombre de morts.

### Une image et un son

Chaque commande, celles de RoadMaper comme les tiennes, peut montrer une image et un
texte et jouer un son sur ton stream. Dans la page **Commandes**, clique sur **Ajouter**,
colonne **Image et son**. RoadMaper fournit 16 images et 12 sons ; tu peux ajouter les
tiens (PNG, JPG, WebP, GIF, MP3, OGG ou WAV, 10 Mo au plus).

- Une commande que tu crées peut se passer de réponse, et jouer seulement un son.
- Les alertes passent l'une après l'autre, avec cinq en attente au plus.
- Une commande refusée, éteinte ou encore en délai ne montre rien. Pour éviter les
  abus, garde un délai sur celles des viewers.
- Vérifie que tu as le droit de diffuser les images et les sons que tu ajoutes.

### Avec WizeBot

Si tu utilises aussi WizeBot, les deux bots peuvent réagir à la même commande :
RoadMaper fait l'action, WizeBot joue son effet ou envoie son message. Il suffit que
le mot soit le même des deux côtés. Choisis lequel des deux joue le son : si tu en mets
un partout, tu entendras les deux. Si tu as déjà une
commande dans WizeBot, écris son mot dans la page **Commandes** : tu n'as rien à refaire
dans WizeBot. Sinon, par exemple pour un son à chaque mort :

1. Dans WizeBot, crée une commande personnalisée `!death` avec ton son.
2. Donne-lui les mêmes droits que dans RoadMaper : streamer et modérateurs.
3. Ne lui mets pas de délai : RoadMaper n'en a pas pour les modérateurs.

Pour une commande ouverte aux viewers, mets le même délai des deux côtés (celui de
RoadMaper est dans la page **Commandes**) : sinon, l'un réagit sans l'autre.

Les commandes que tu crées seulement dans WizeBot ne gênent pas RoadMaper : il
ignore celles qu'il ne connaît pas.

## Tes données

Tout ce qui t'appartient est sur ton PC, dans un seul dossier : **Paramètres**,
**Logiciel**, **Ouvrir le dossier** (`%APPDATA%\RoadMaper`). Copie-le pour le
sauvegarder. Une mise à jour ou une désinstallation n'y touche pas. Il contient aussi
l'accès à ton compte Twitch : ne le partage pas et ne le montre pas en stream.

Dans la version navigateur, ce sont le dossier `userdata/` et le fichier `.env` du
projet. Git les ignore, donc rien n'est publié.

Pour donner le bot à quelqu'un, envoie le lien de cette page, jamais ton dossier.
Le projet ne contient aucune fiche, seulement les [exemples](#exemples-de-fiches) de
cette page : chaque personne part d'une bibliothèque vide.

**Remettre la fiche à zéro**, sur la page En direct, efface la progression et les
morts d'un run mais garde tes étapes et tes compteurs. **Supprimer** enlève la fiche, depuis
la page Jeux ou depuis la fiche. Dans les deux cas, une copie va dans la **Corbeille**
de la page Jeux, d'où tu peux la restaurer.

Le dashboard n'est accessible que depuis ton PC. RoadMaper ne contacte que Twitch,
Steam pour les succès et les jaquettes, Google pour les polices, et GitHub pour les
nouvelles versions, installées seulement si tu cliques.

## Pour les développeurs

```bash
pip install -r requirements-dev.txt
python -m pytest
```

| Dossier | Rôle |
|---|---|
| `bot.py` | Commandes du chat |
| `logiciel.py`, `roadmaper.spec`, `installateur.iss` | Fenêtre du logiciel Windows, sa fabrication et son installateur |
| `modules/version.py`, `modules/updater.py` | Numéro de version, à changer avant de publier, et mise à jour en un clic |
| `dashboard/` | Serveur Flask et interface (modules JavaScript, sans étape de build) |
| `dashboard/static/js/decor.js` | Décors animés des thèmes |
| `modules/run_model.py` | Types de run et champs modifiables |
| `modules/settings_manager.py` | Thèmes, sections, commandes et leurs délais |
| `modules/alerts.py`, `modules/media.py` | Images et sons des commandes, et fichiers ajoutés par le streamer |
| `dashboard/static/js/sounds.js`, `dashboard/static/alertes/` | Sons fabriqués par le navigateur, et dessins fournis |
| `modules/paths.py` | Emplacement de chaque fichier |

Le bot et le dashboard sont deux process qui partagent les fichiers de
`userdata/`, avec un verrou par fichier. `ROADMAPER_DATA=/un/dossier` lance une
instance isolée, sans toucher à tes données ni à ton `.env`.

**`construire_logiciel.bat`** fabrique `dist\RoadMaper\RoadMaper.exe`, puis
l'installateur si [Inno Setup](https://jrsoftware.org/isdl.php) est présent. Pour que la
mise à jour en un clic trouve une version, sa release doit s'appeler `v1.2.3` et contenir
`RoadMaper-Installation-1.2.3.exe`.

`DEFAULT_CLIENT_ID`, dans `modules/twitch_api.py`, désigne l'application Twitch
« RoadMaper ». Si tu distribues ta propre version, remplace-le par le tien (type
de client « Public », aucun secret à fournir).

## Licence

[MIT](LICENSE)
