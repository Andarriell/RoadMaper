"""Ce qui n'existe que dans le logiciel : le dossier des données, les mises à jour
et les raccourcis."""

import os

from flask import Blueprint, jsonify

import config
from dashboard import hotkeys
from dashboard.web import body
from modules import paths, updater, version
from modules.errors import UserError

bp = Blueprint("desktop", __name__)

@bp.before_request
def only_in_software():
    if not config.DESKTOP:
        raise UserError("Disponible seulement dans le logiciel.", 404)


@bp.post("/api/desktop/folder")
def api_open_folder():
    body()
    os.startfile(paths.HOME_DIR)
    return jsonify({"ok": True})


@bp.post("/api/desktop/version")
def api_version():
    """« force » : le streamer vient de cliquer sur « Chercher une mise à jour »."""
    available = version.check(force=body().get("force") is True)
    return jsonify({"available": available, "url": version.DOWNLOAD_URL,
                    "installable": bool(version.installer()) and updater.can_install()})


@bp.get("/api/desktop/update")
def api_update_state():
    return jsonify(updater.state())


@bp.post("/api/desktop/update")
def api_update():
    """La page ne choisit ni l'adresse ni le fichier : seulement quand commencer."""
    if body().get("cancel") is True:
        updater.cancel()
    else:
        updater.start()
    return jsonify(updater.state())


@bp.post("/api/desktop/hotkeys")
def api_hotkeys():
    return jsonify({"refused": hotkeys.reload(capture=body().get("capture") is True)})

