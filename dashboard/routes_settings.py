"""Paramètres : apparence, logo, comptes Twitch et Steam, bot, overlay."""

import os
import re

from flask import Blueprint, jsonify, request, send_from_directory

import config
from dashboard import bot_process
from dashboard.web import body
from modules import live_state, private_store, settings_manager as sm, steam_manager, twitch_api
from modules.errors import UserError
from modules.paths import BRANDING_DIR

bp = Blueprint("settings", __name__)

MAX_LOGO = 2 * 1024 * 1024
# Type réel lu dans les premiers octets : l'extension ne prouve rien. Le SVG est
# exclu, il peut contenir du script.
_SIGNATURES = ((b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpg"), (b"GIF87a", "gif"), (b"GIF89a", "gif"))

_device_login: dict = {}


@bp.post("/api/settings")
def api_settings():
    return jsonify(sm.save_settings(body()))


def _image_type(head: bytes) -> str | None:
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return next((ext for magic, ext in _SIGNATURES if head.startswith(magic)), None)


@bp.post("/api/settings/logo")
def api_logo():
    file = request.files.get("logo")
    content = file.read(MAX_LOGO + 1) if file else b""
    if len(content) > MAX_LOGO:
        raise UserError("Image trop lourde : 2 Mo maximum.")
    ext = _image_type(content)
    if not ext:
        raise UserError("Choisis une image PNG, JPG, GIF ou WebP.")
    _delete_logo()
    filename = f"logo.{ext}"
    with open(os.path.join(BRANDING_DIR, filename), "wb") as f:
        f.write(content)
    sm.set_logo(filename)
    return jsonify({"logo": filename})


@bp.delete("/api/settings/logo")
def api_logo_delete():
    _delete_logo()
    sm.set_logo(None)
    return jsonify({"logo": None})


def _delete_logo():
    for name in os.listdir(BRANDING_DIR):
        if name.startswith("logo."):
            os.remove(os.path.join(BRANDING_DIR, name))


@bp.get("/logo")
def logo():
    name = sm.load_settings()["logo"]
    if not name or not re.fullmatch(r"logo\.(png|jpg|gif|webp)", name):
        return "", 404
    return send_from_directory(BRANDING_DIR, name)


# ── Twitch ───────────────────────────────────────────────────────────────────

@bp.get("/api/accounts")
def api_accounts():
    twitch = private_store.load().get("twitch") or {}
    return jsonify({
        "twitch": {
            "connected": twitch_api.is_configured(),
            "expired": live_state.bot_status()["fix"] == "compte",
            "login": twitch.get("login", ""),
            "renewable": bool(twitch),
            "channel": config.get("TWITCH_CHANNEL"),
            "client_id": twitch_api.client_id() if twitch or twitch_api.DEFAULT_CLIENT_ID else "",
            "has_default_app": bool(twitch_api.DEFAULT_CLIENT_ID),
        },
        "steam": {"connected": bool(config.get("STEAM_API_KEY") and config.get("STEAM_ID")), "steam_id": config.get("STEAM_ID")},
    })


@bp.post("/api/twitch/connect")
def api_twitch_connect():
    app_id = str(body().get("client_id") or twitch_api.DEFAULT_CLIENT_ID).strip()
    info = twitch_api.start_device_login(app_id)
    _device_login.clear()
    _device_login.update(client_id=app_id, device_code=info.pop("device_code"))
    return jsonify(info)


@bp.post("/api/twitch/poll")
def api_twitch_poll():
    body()
    if not _device_login:
        raise UserError("Aucune connexion en cours.")
    login = twitch_api.finish_device_login(_device_login["client_id"], _device_login["device_code"])
    if login:
        _device_login.clear()
        if not config.get("TWITCH_CHANNEL"):
            config.save({"TWITCH_CHANNEL": login})
        bot_process.restart()
    return jsonify({"login": login})


@bp.post("/api/twitch/channel")
def api_twitch_channel():
    channel = str(body().get("channel") or "").strip().lstrip("@#").lower()
    if not re.fullmatch(r"[a-z0-9_]{2,25}", channel):
        raise UserError("Écris le nom de la chaîne tel qu'il apparaît dans son adresse : twitch.tv/nom")
    if twitch_api.is_configured():
        try:
            twitch_api.channel_category(channel)
        except twitch_api.TwitchError as e:
            # Twitch en panne ou compte expiré : ce n'est pas la faute du nom.
            if getattr(e, "fix", "") == "chaine":
                raise
    config.save({"TWITCH_CHANNEL": channel})
    bot_process.restart_if_wanted()
    return jsonify({"channel": channel})


@bp.post("/api/twitch/disconnect")
def api_twitch_disconnect():
    body()
    bot_process.stop_if_ours()
    live_state.bot_stopped()  # une ancienne erreur de compte n'a plus lieu d'être
    twitch_api.logout()
    config.save({"TWITCH_TOKEN": ""})
    return jsonify({"ok": True})


@bp.get("/api/twitch/categories")
def api_categories():
    return jsonify(twitch_api.search_categories(request.args.get("q", "")))


@bp.post("/api/bot")
def api_bot():
    action = body().get("action")
    if action == "start":
        bot_process.start()
    elif action == "stop":
        bot_process.stop()
    else:
        raise UserError("Action inconnue.")
    return jsonify(bot_process.status())


# ── Steam ────────────────────────────────────────────────────────────────────

@bp.post("/api/steam/account")
def api_steam_account():
    p = body()
    key, steam_id = str(p.get("api_key") or "").strip(), str(p.get("steam_id") or "").strip()
    if not re.fullmatch(r"[0-9A-Fa-f]{32}", key):
        raise UserError("La clé Steam fait 32 caractères (chiffres et lettres de A à F).")
    if not re.fullmatch(r"7656\d{13}", steam_id):
        raise UserError("L'identifiant Steam est un nombre de 17 chiffres qui commence par 7656.")
    games = steam_manager.get_owned_games(key, steam_id)  # échoue si la clé est refusée
    config.save({"STEAM_API_KEY": key, "STEAM_ID": steam_id})
    return jsonify({"games": len(games)})


# ── Overlay ──────────────────────────────────────────────────────────────────

@bp.post("/api/overlay/key")
def api_overlay_key():
    body()
    return jsonify({"key": private_store.renew_overlay_key()})
