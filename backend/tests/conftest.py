import os
from datetime import datetime, timedelta, timezone

import pytest

# Vor dem Import der App setzen: eigene In-Memory-Datenbank, kein .env nötig
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-only-used-in-the-test-suite")
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["INVITE_CODE"] = "boxbox"

from flask_jwt_extended import create_access_token  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

from app.app import create_app  # noqa: E402
from app.database import db  # noqa: E402
from app.limiter import limiter  # noqa: E402
from app.models import Driver, DriverNumber, Group, Race, Season, Team, Track, User  # noqa: E402

DRIVERS = [
    ("VER", "Max Verstappen", "1"), ("NOR", "Lando Norris", "4"), ("LEC", "Charles Leclerc", "16"),
    ("PIA", "Oscar Piastri", "81"), ("RUS", "George Russell", "63"), ("HAM", "Lewis Hamilton", "44"),
    ("ANT", "Kimi Antonelli", "12"), ("ALO", "Fernando Alonso", "14"), ("SAI", "Carlos Sainz", "55"),
    ("ALB", "Alexander Albon", "23"), ("GAS", "Pierre Gasly", "10"), ("HUL", "Nico Hülkenberg", "27"),
]


@pytest.fixture
def app():
    app = create_app()
    with app.app_context():
        limiter.reset()
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def data(app):
    """Eine Saison mit 12 Fahrern, ein offenes Sprintwochenende, eine Gruppe mit einem Mitglied."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    season = Season(year=2026, finished=False, standings={})
    team = Team(name="Team", team_color="FFFFFF")
    track = Track(name="Test Grand Prix", country="Testland", city="Teststadt")
    db.session.add_all([season, team, track])
    db.session.flush()
    for code, name, number in DRIVERS:
        db.session.add(DriverNumber(driver=Driver(name=name, code=code), season=season, number=number, team=team))
    race = Race(
        season=season.id, round=1, track=track.id, finished=False, is_sprint=True,
        deadline_sprint_quali=now + timedelta(days=1), deadline_sprint=now + timedelta(days=1, hours=4),
        deadline_quali=now + timedelta(days=2), deadline_race=now + timedelta(days=3),
    )
    member = User(username="member", email="member@example.com", password=generate_password_hash("test1234"))
    outsider = User(username="outsider", email="outsider@example.com", password=generate_password_hash("test1234"))
    group = Group(name="gruppe", users=[member])
    db.session.add_all([race, member, outsider, group])
    db.session.commit()
    return {"race": race, "group": group, "member": member, "outsider": outsider}


def auth(user):
    return {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}
