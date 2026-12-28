"""
Accès au dashboard : une page de connexion et un cookie de session.

Tant qu'aucun mot de passe n'existe (premier lancement), seule la page qui
permet d'en choisir un est accessible, et uniquement depuis cette machine.

Dans le logiciel, il n'y a pas de mot de passe à choisir : la fenêtre s'ouvre avec
une clé à usage unique. Les autres programmes du PC, navigateur compris, peuvent
joindre le même port mais n'ont pas cette clé.
"""

import hmac
import secrets
import time
from urllib.parse import urlparse

from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for

import config
from dashboard.web import body
from modules import game_manager, private_store, settings_manager
from modules.errors import UserError

bp = Blueprint("auth", __name__)

MIN_PASSWORD = 8
_MAX_FAILURES = 5
_LOCK_SECONDS = 30
_failures = {"count": 0, "until": 0.0}

_PUBLIC = {"static", "auth.login", "auth.login_submit", "auth.setup", "auth.setup_submit", "auth.open_window"}
_OVERLAY = {"overlay.page", "overlay.state", "alerts.page", "alerts.state", "alerts.media_file"}
_LOCAL_HOSTS = {"localhost", "127.0.0.1"}
_window_key: str | None = None


def is_setup_needed() -> bool:
    return not config.DESKTOP and not config.get("DASHBOARD_PASSWORD")


def same(a: str, b: str) -> bool:
    """Comparaison en temps constant. En octets : compare_digest refuse les
    accents dans du texte, ce qui bloquait un mot de passe comme « été »."""
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def _session_mark() -> str:
    """Lie la session au mot de passe : le changer déconnecte partout."""
    key = private_store.session_secret().encode()
    return hmac.new(key, config.get("DASHBOARD_PASSWORD").encode("utf-8"), "sha256").hexdigest()


def is_logged_in() -> bool:
    return not is_setup_needed() and same(session.get("mark", ""), _session_mark())


@bp.before_app_request
def protect():
    # Une page d'un autre site ouverte dans le même navigateur n'a rien à
    # envoyer ici, quel que soit le type de requête.
    origin = request.headers.get("Origin")
    if request.method != "GET" and origin and urlparse(origin).netloc != request.host:
        return jsonify({"error": "Origine refusée."}), 403

    if is_setup_needed():
        # Sans mot de passe, on vérifie aussi le nom d'hôte : un site malveillant
        # peut faire pointer son domaine vers 127.0.0.1 (DNS rebinding).
        if request.host.rsplit(":", 1)[0] not in _LOCAL_HOSTS:
            return "Ouvre http://localhost:%d sur ce PC." % config.DASHBOARD_PORT, 403
        if request.endpoint in ("static", "auth.setup", "auth.setup_submit"):
            return None
        return redirect(url_for("auth.setup"))

    if request.endpoint in _PUBLIC or is_logged_in():
        return None
    if request.endpoint in _OVERLAY and same(request.args.get("key", ""), private_store.overlay_key()):
        return None
    if request.path.startswith("/api/"):
        return jsonify({"error": "Session expirée, reconnecte-toi.", "login": True}), 401
    return redirect(url_for("auth.login"))


def _open_session():
    session.permanent = True
    session["mark"] = _session_mark()


def window_url() -> str:
    """Adresse à ouvrir dans la fenêtre du logiciel, valable une seule fois."""
    global _window_key
    _window_key = secrets.token_urlsafe(32)
    return f"http://localhost:{config.DASHBOARD_PORT}/ouvrir?cle={_window_key}"


@bp.get("/ouvrir")
def open_window():
    global _window_key
    if not _window_key or not same(request.args.get("cle", ""), _window_key):
        return redirect(url_for("auth.login"))
    _window_key = None
    _open_session()
    first_time = settings_manager.is_untouched() and not game_manager.list_games()
    return redirect("/#bienvenue" if first_time else "/")


@bp.get("/connexion")
def login():
    if is_logged_in():
        return redirect("/")
    return render_template("login.html", setup=False, no_password=not config.get("DASHBOARD_PASSWORD"))


@bp.post("/connexion")
def login_submit():
    # Sans ce contrôle, un mot de passe vide ouvrirait un logiciel qui n'en a pas.
    if not config.get("DASHBOARD_PASSWORD"):
        raise UserError("Ouvre RoadMaper depuis le logiciel.", 403)
    now = time.monotonic()
    if now < _failures["until"]:
        raise UserError(f"Trop d'essais. Attends {int(_failures['until'] - now) + 1} secondes.", 429)
    if not same(str(body().get("password", "")), config.get("DASHBOARD_PASSWORD")):
        _failures["count"] += 1
        if _failures["count"] >= _MAX_FAILURES:
            _failures.update(count=0, until=now + _LOCK_SECONDS)
        raise UserError("Mot de passe incorrect.", 403)
    _failures["count"] = 0
    _open_session()
    return jsonify({"ok": True})


@bp.post("/deconnexion")
def logout():
    session.clear()
    return jsonify({"ok": True})


@bp.get("/installation")
def setup():
    return render_template("login.html", setup=True) if is_setup_needed() else redirect("/")


@bp.post("/installation")
def setup_submit():
    if not is_setup_needed():
        raise UserError("Le dashboard est déjà configuré.", 403)
    save_password(body().get("password"))
    _open_session()
    return jsonify({"ok": True})


@bp.post("/api/password")
def change_password():
    payload = body()
    if not same(str(payload.get("current", "")), config.get("DASHBOARD_PASSWORD")):
        raise UserError("Le mot de passe actuel est incorrect.", 403)
    save_password(payload.get("password"))
    _open_session()
    return jsonify({"ok": True})


def save_password(value):
    value = value.strip() if isinstance(value, str) else ""
    if not MIN_PASSWORD <= len(value) <= 200:
        raise UserError(f"Choisis un mot de passe d'au moins {MIN_PASSWORD} caractères.")
    try:
        config.save({"DASHBOARD_PASSWORD": value})
    except ValueError as e:
        raise UserError(str(e)) from e
