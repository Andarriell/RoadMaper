"""Outils communs aux routes du dashboard."""

from flask import request

from modules.death_counter import DeathCounter
from modules.errors import UserError

deaths = DeathCounter()


def body() -> dict:
    """Corps JSON de la requête. Exiger du JSON protège aussi du CSRF : un autre
    site ne peut pas en envoyer sans l'accord du navigateur (CORS)."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise UserError("Requête invalide.")
    return payload
