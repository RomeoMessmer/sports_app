from datetime import timezone

from flask import Blueprint, current_app
from flask_jwt_extended import jwt_required

from app.database import db
from app.demo import is_demo
from app.models import Track, Season

home_bp = Blueprint("home", __name__, url_prefix="/home")


def serialize_race(race):
    if race is None:
        return None
    track = db.session.get(Track, race.track)
    return {
        "id": race.id,
        "name": track.name,
        "location": track.city,
        "country": track.country,
        "round": race.round,
        "start": race.deadline_race.replace(tzinfo=timezone.utc).isoformat(),
        "sprint": race.is_sprint,
        "deadlineSprintQuali": race.deadline_sprint_quali.replace(tzinfo=timezone.utc).isoformat() if race.deadline_sprint_quali else None,
        "deadlineSprint": race.deadline_sprint.replace(tzinfo=timezone.utc).isoformat() if race.deadline_sprint else None,
        "deadlineQuali": race.deadline_quali.replace(tzinfo=timezone.utc).isoformat(),
        "deadlineRace": race.deadline_race.replace(tzinfo=timezone.utc).isoformat(),
    }


def current_season():
    return Season.query.filter_by(finished=False).order_by(Season.year).first()


@home_bp.get("/")
@jwt_required(optional=True)
def get_home_data():
    season = current_season()
    next_race = serialize_race(season.next_race if season else None)
    return {"next_race": next_race, "demo": is_demo()}


@home_bp.get("/legal")
def get_legal():
    """Betreiber für Impressum und Datenschutzerklärung (LEGAL_* in .env)."""
    return {**current_app.config["LEGAL"], "demo": is_demo()}
