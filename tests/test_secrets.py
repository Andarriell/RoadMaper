import logging

import pytest
import requests

import config
from modules import paths, private_store, steam_manager, twitch_api
from modules.logging_setup import _RedactingFormatter, register_secret


def test_les_secrets_sont_masques_dans_les_logs():
    register_secret("oauth:abcdef123456")
    record = logging.LogRecord("x", logging.ERROR, "", 0, 'Login unsuccessful with token "abcdef123456"', (), None)
    assert "abcdef123456" not in _RedactingFormatter("%(message)s").format(record)


def test_la_cle_steam_ne_sort_pas_dans_les_logs(monkeypatch, caplog):
    def refuse(url, params=None, timeout=None):
        r = requests.Response()
        r.status_code, r.url = 403, requests.Request("GET", url, params=params).prepare().url
        return r
    monkeypatch.setattr(steam_manager.requests, "get", refuse)
    with pytest.raises(steam_manager.SteamAPIError):
        steam_manager.get_owned_games("CLESTEAM123", "1")
    assert "CLESTEAM123" not in caplog.text


def test_env_refuse_l_injection_de_ligne():
    with pytest.raises(ValueError):
        config.save({"TWITCH_CHANNEL": "x\nDASHBOARD_PASSWORD=pirate"})


def test_env_garde_les_caracteres_speciaux(monkeypatch):
    monkeypatch.setenv("DASHBOARD_PASSWORD", "")
    value = "l'été #1 \"ok\" $HOME \\ fin"
    config.save({"DASHBOARD_PASSWORD": value})
    from dotenv import dotenv_values
    assert dotenv_values(paths.ENV_FILE)["DASHBOARD_PASSWORD"] == value


def test_jeton_twitch_renouvele_une_seule_fois(monkeypatch):
    """Un jeton de renouvellement ne sert qu'une fois chez Twitch."""
    calls = []

    def post(method, url, timeout=None, data=None, **kwargs):
        calls.append(data["refresh_token"])
        r = requests.Response()
        r.status_code = 200
        r._content = b'{"access_token": "nouveau-jeton", "refresh_token": "suivant-123", "expires_in": 14400}'
        return r
    monkeypatch.setattr(twitch_api.requests, "request", post)
    with private_store.private_lock():
        private_store.set_twitch({"client_id": "c" * 30, "login": "robot", "access_token": "ancien-jeton",
                                  "refresh_token": "premier-123", "expires_at": 0})
    assert twitch_api.access_token() == "nouveau-jeton"
    assert twitch_api.access_token() == "nouveau-jeton"
    assert calls == ["premier-123"]
