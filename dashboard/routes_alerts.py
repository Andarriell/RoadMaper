"""
Alertes : la deuxième source OBS, qui montre l'image et joue le son d'une
commande, et les fichiers que le streamer y ajoute.

La page et ses fichiers s'ouvrent avec la même clé que l'overlay (voir auth.py).
"""

from flask import Blueprint, jsonify, render_template, request, send_from_directory

from dashboard.web import body
from modules import alerts, media
from modules import settings_manager as sm
from modules.errors import UserError
from modules.paths import MEDIA_DIR

bp = Blueprint("alerts", __name__)


@bp.get("/alertes")
def page():
    return render_template("alerts.html")


@bp.get("/api/alerts")
def state():
    result = alerts.since(request.args.get("after", type=int))
    if result["alerts"]:
        result["theme"] = sm.load_settings()["theme"]
    return jsonify(result)


@bp.post("/api/alerts/demo")
def api_demo():
    """Reste affichée le temps de placer la source ; une vraie alerte la remplace."""
    body()
    alerts.push(alerts.DEMO, alerts.DEMO["text"], demo=True)
    return jsonify({"seconds": alerts.DEMO["seconds"]})


@bp.post("/api/media/<kind>")
def api_media_add(kind):
    if kind not in ("image", "son"):
        raise UserError("Type de fichier inconnu.", 404)
    # Le reste de l'envoi (nom du fichier, séparateurs) tient dans 64 Ko.
    request.max_content_length = media.MAX_SIZE + 64 * 1024
    file = request.files.get("file")
    if not file:
        raise UserError("Aucun fichier reçu.")
    name = media.save(file.filename, file.read(), kind)
    return jsonify({"name": name, "media": media.list_files()})


@bp.delete("/api/media/<name>")
def api_media_delete(name):
    # Avant de toucher aux commandes : « crane » est une image fournie, pas un fichier.
    if not (media.is_image(name) or media.is_sound(name)):
        raise UserError("Fichier inconnu.", 404)
    settings = sm.forget_media(name)
    media.delete(name)
    return jsonify({"media": media.list_files(), "settings": settings})


@bp.get("/media/<name>")
def media_file(name):
    if not (media.is_image(name) or media.is_sound(name)):
        return "", 404
    return send_from_directory(MEDIA_DIR, name, mimetype=media.mimetype(name))
