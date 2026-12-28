"""
Mise à jour en un clic : télécharge l'installateur publié sur GitHub, puis le fait
lancer par logiciel.py une fois la fenêtre fermée.

RoadMaper n'est pas signé. La vérification est donc celle-ci : le fichier vient du
dépôt officiel, en HTTPS, et son empreinte est celle que GitHub a calculée à la
publication. Au moindre écart, rien n'est lancé.
"""

import hashlib
import logging
import os
import shutil
import sys
import threading
import time

import requests

from modules import paths, version
from modules.errors import UserError

logger = logging.getLogger(__name__)

FOLDER = os.path.join(paths.HOME_DIR, "mise-a-jour")
_CHUNK = 256 * 1024

# Fourni par logiciel.py : ferme la fenêtre, puis lance le fichier reçu.
install = None

_lock = threading.Lock()
_cancelled = threading.Event()
_state = {"step": "", "percent": 0, "error": ""}


class _Cancelled(Exception):
    pass


def can_install() -> bool:
    """Seulement pour un RoadMaper installé : une copie posée dans un dossier
    resterait à l'ancienne version, à côté de la nouvelle."""
    return paths.FROZEN and os.path.isfile(os.path.join(os.path.dirname(sys.executable), "unins000.exe"))


def state() -> dict:
    return dict(_state)


def start():
    with _lock:
        if _state["step"]:
            return
        installer = version.installer()
        if not installer or not can_install():
            raise UserError("Aucune mise à jour à installer.")
        _cancelled.clear()
        _state.update(step="telechargement", percent=0, error="")
    threading.Thread(target=_run, args=(installer,), name="mise-a-jour", daemon=True).start()


def cancel():
    _cancelled.set()


def _run(installer: dict):
    try:
        path = _download(installer)
        with _lock:
            if _cancelled.is_set():
                raise _Cancelled
            _state["step"] = "installation"  # à partir d'ici, on n'annule plus
        logger.info(f"⬆️ Mise à jour vers la version {installer['version']}")
        install(path)
        return
    except _Cancelled:
        error = ""
    except UserError as e:
        error = str(e)
    except requests.RequestException as e:
        logger.warning(f"⚠️ Téléchargement de la mise à jour interrompu : {type(e).__name__}")
        error = "Le téléchargement s'est interrompu. Vérifie ta connexion internet, puis réessaie."
    except OSError:
        logger.exception("⚠️ Mise à jour impossible à enregistrer")
        error = "Impossible d'enregistrer la mise à jour. Vérifie qu'il reste de la place sur le disque."
    except Exception:
        logger.exception("⚠️ Mise à jour impossible")
        error = "La mise à jour a échoué. Rien n'a changé, tu peux réessayer."
    clean()
    _state.update(step="", percent=0, error=error)


def _download(installer: dict) -> str:
    clean()
    os.makedirs(FOLDER, exist_ok=True)
    path = os.path.join(FOLDER, installer["name"])
    digest, received = hashlib.sha256(), 0
    with requests.get(installer["url"], headers={"User-Agent": "RoadMaper"}, stream=True, timeout=20) as r:
        r.raise_for_status()
        # GitHub renvoie vers son serveur de fichiers : jamais vers du HTTP simple.
        if not r.url.startswith("https://"):
            raise UserError("L'adresse de téléchargement n'est pas sûre. Rien n'a été installé.")
        with open(path, "wb") as f:
            for chunk in r.iter_content(_CHUNK):
                if _cancelled.is_set():
                    raise _Cancelled
                received += len(chunk)
                if received > installer["size"]:
                    break
                f.write(chunk)
                digest.update(chunk)
                _state["percent"] = received * 100 // installer["size"]
    if received != installer["size"] or digest.hexdigest() != installer["sha256"]:
        logger.error("⚠️ Mise à jour refusée : le fichier reçu n'est pas celui publié.")
        raise UserError("Le fichier reçu n'est pas celui qui a été publié. Rien n'a été installé, réessaie.")
    return path


def clean():
    shutil.rmtree(FOLDER, ignore_errors=True)


def clean_after_update():
    """L'installateur rouvre RoadMaper avant de s'être fermé : son fichier reste
    verrouillé un instant."""
    for _ in range(5):
        if not os.path.isdir(FOLDER) or _state["step"]:
            return
        clean()
        time.sleep(2)
