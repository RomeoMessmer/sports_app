"""
Begrenzung von Anfragen, damit niemand Passwörter oder Einladungscodes durchprobieren kann.

Gezählt wird standardmäßig im Speicher des Prozesses. Bei mehreren Server-Prozessen
RATELIMIT_STORAGE_URI auf einen gemeinsamen Speicher (z. B. Redis) setzen.
"""
from flask import request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)


def login_email():
    """Zählt pro Konto, egal von welcher IP-Adresse die Versuche kommen."""
    data = request.get_json(silent=True)
    email = data.get("email") if isinstance(data, dict) else None
    return f"email:{email.strip().lower()}" if isinstance(email, str) else get_remote_address()


def current_user_id():
    verify_jwt_in_request()
    return f"user:{get_jwt_identity()}"


def was_rejected(response):
    """Nur fehlgeschlagene Versuche zählen."""
    return response.status_code in (401, 403)
