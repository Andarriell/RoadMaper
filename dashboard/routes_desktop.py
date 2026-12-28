"""Ce qui n'existe que dans le logiciel : le dossier des données et la reprise de
la version navigateur. logiciel.py fournit les deux fonctions liées à la fenêtre."""

import os

from flask import Blueprint, jsonify

import config
from dashboard import bot_process
from dashboard.web import body
from modules import app_data, paths
from modules.errors import UserError

bp = Blueprint("desktop", __name__)

choose_folder = None
restart = None


@bp.before_request
def only_in_software():
    if not config.DESKTOP:
        raise UserError("Disponible seulement dans le logiciel.", 404)


@bp.post("/api/desktop/folder")
def api_open_folder():
    body()
    os.startfile(paths.HOME_DIR)
    return jsonify({"ok": True})


@bp.post("/api/desktop/import")
def api_import():
    """Le dossier vient de la boîte de dialogue de Windows, pas de la requête :
    la page ne peut pas faire copier un chemin de son choix."""
    body()
    folder = choose_folder()
    if not folder:
        return jsonify({"imported": False})
    bot_process.stop_if_ours()
    app_data.import_from(folder)
    restart()
    return jsonify({"imported": True})
