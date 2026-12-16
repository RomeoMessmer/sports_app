"""
Öffentliche Demo (DEMO=1): Besucher spielen ohne Passwort als Paul in erfundenen Gruppen.

Alle teilen sich dieses Konto. Deshalb kann man nur Tipps abgeben, und alles wird beim Start
und danach stündlich zurückgesetzt. Die Demo nutzt immer eine eigene Datenbank (app/config.py).
"""
import secrets

from flask import abort, current_app, request

from app.models import User
from app.seed import DEMO_USER, seed

# Schreibende Anfragen, die in der Demo erlaubt sind. Alles andere ist gesperrt
ALLOWED = {"auth.demo_login", "auth.logout", "group.post_guess"}


def is_demo() -> bool:
    return current_app.config["DEMO"]


def block_changes() -> None:
    """Vor jeder Anfrage: In der Demo ist alles außer Lesen und Tippen gesperrt."""
    if is_demo() and request.method not in ("GET", "HEAD", "OPTIONS") and request.endpoint not in ALLOWED:
        abort(403, description="Das ist in der Demo nicht möglich")


def demo_user() -> User | None:
    return User.query.filter_by(username=DEMO_USER).first()


def reset_demo() -> None:
    if not is_demo():  # seed() löscht alles, deshalb hier noch einmal prüfen
        raise RuntimeError("Nur im Demo-Modus erlaubt")
    seed(password=secrets.token_urlsafe(32))
