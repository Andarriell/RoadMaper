"""
Dashboard web de RoadMaper.

Lancement : python dashboard/app.py, ou demarrer.bat qui ouvre aussi le
navigateur et lance le bot. Accessible sur http://localhost:5000, depuis ce PC
uniquement.
"""

import logging
import os
import sys
from datetime import timedelta

from flask import Flask, jsonify, render_template
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

# Permet d'importer depuis la racine du projet.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
from dashboard import auth, routes_alerts, routes_channel, routes_desktop, routes_overlay, routes_runs, routes_settings  # noqa: E402
from modules import alerts, hotkeys, media, private_store  # noqa: E402
from modules import settings_manager as sm  # noqa: E402
from modules.version import VERSION  # noqa: E402
from modules.errors import UserError  # noqa: E402
from modules.run_model import MODULES, RUN_TYPES  # noqa: E402

logger = logging.getLogger(__name__)

# Tout est servi par le dashboard, sauf les polices et les jaquettes. Aucun
# script en ligne : un texte saisi dans le chat ne peut donc jamais s'exécuter.
_CSP = "; ".join((
    "default-src 'self'",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src https://fonts.gstatic.com",
    "img-src 'self' data: blob: https://static-cdn.jtvnw.net https://cdn.cloudflare.steamstatic.com https://shared.cloudflare.steamstatic.com",
    "frame-ancestors 'self'", "base-uri 'none'", "form-action 'self'", "object-src 'none'",
))


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=private_store.session_secret(),
        # Les cookies ne distinguent pas les ports : sans lui, une instance de
        # démonstration déconnecterait la vraie.
        SESSION_COOKIE_NAME=f"roadmaper_{config.DASHBOARD_PORT}",
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_HTTPONLY=True,
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
        MAX_CONTENT_LENGTH=4 * 1024 * 1024,
    )
    # L'ordre des thèmes, sections et commandes est voulu : ni Flask ni Jinja ne
    # doivent trier les clés.
    app.json.sort_keys = False
    app.jinja_env.policies["json.dumps_kwargs"] = {"sort_keys": False}
    for module in (auth, routes_runs, routes_channel, routes_settings, routes_overlay, routes_alerts, routes_desktop):
        app.register_blueprint(module.bp)

    @app.context_processor
    def common():
        settings = sm.load_settings()
        theme = settings["theme"]
        return {
            "settings": settings,
            "theme_css": sm.theme_css(theme),
            "font_urls": [sm.font_url(theme[k]) for k in ("font_title", "font_body")],
        }

    @app.get("/")
    def index():
        return render_template("dashboard.html", boot={
            "settings": sm.load_settings(),
            "overlay_key": private_store.overlay_key(),
            "desktop": config.DESKTOP,
            "version": VERSION,
            "media": media.list_files(),
            "catalog": {
                "run_types": RUN_TYPES, "modules": MODULES, "presets": sm.PRESETS, "fonts": sm.FONTS,
                "shapes": sm.SHAPES, "decors": sm.DECORS, "sections": sm.SECTIONS, "overlay_parts": sm.OVERLAY_PARTS,
                "overlay_layouts": sm.OVERLAY_LAYOUTS,
                "hotkeys": {"actions": hotkeys.ACTIONS, "keys": {code: name for name, code in hotkeys.KEYS.items()}},
                "alerts": {"images": alerts.IMAGES, "sounds": alerts.SOUNDS, "limits": alerts.LIMITS, "max_text": alerts.MAX_TEXT,
                           "max_file": media.MAX_SIZE},
                "commands": {k: {"label": d, "mod": m} for k, (d, m, _) in sm.COMMANDS.items()},
            },
        })

    @app.after_request
    def headers(response):
        response.headers["Content-Security-Policy"] = _CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"  # le lien d'overlay contient une clé
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.errorhandler(UserError)
    def user_error(e):
        return jsonify({"error": str(e)}), e.status

    @app.errorhandler(TimeoutError)
    def lock_timeout(e):
        logger.warning(f"⚠️ Verrou occupé sur une route du dashboard : {e}")
        return jsonify({"error": "Fichier momentanément occupé, réessaie dans quelques secondes."}), 503

    @app.errorhandler(Exception)
    def unexpected(e):
        if isinstance(e, RequestEntityTooLarge):
            return jsonify({"error": "Fichier trop lourd."}), e.code
        if isinstance(e, HTTPException):
            return jsonify({"error": e.description}), e.code
        logger.exception("⚠️ Erreur inattendue dans le dashboard")
        return jsonify({"error": "Erreur inattendue. Le détail est dans logs/streambot.log."}), 500

    return app


def run():
    logger.info(f"🎛️  Dashboard disponible sur http://localhost:{config.DASHBOARD_PORT}")
    # threaded : l'overlay, le dashboard et un appel Twitch lent ne se bloquent pas.
    # load_dotenv=False : sinon Flask charge aussi le .env du dossier courant, et
    # une instance isolée par ROADMAPER_DATA récupère les vrais identifiants.
    create_app().run(host="127.0.0.1", port=config.DASHBOARD_PORT, debug=False, threaded=True, load_dotenv=False)


if __name__ == "__main__":
    run()
