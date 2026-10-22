from datetime import timezone

from flask import Blueprint
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.database import db
from app.models import Track, Season, User

home_bp = Blueprint("home", __name__, url_prefix="/home")


def serialize_race(race):
    if race is None:
        return None
    track = db.session.get(Track, race.track)
    return {
        "id": race.id,
        "name": track.name,
        "location": track.location,
        "country": track.country,
        "round": race.round,
        "start": race.deadline_race.replace(tzinfo=timezone.utc).isoformat(),
    }


def current_season():
    return Season.query.filter_by(finished=False).order_by(Season.year).first()


@home_bp.get("/")
@jwt_required(optional=True)
def get_home_data():
    season = current_season()
    next_race = serialize_race(season.next_race if season else None)

    identity = get_jwt_identity()
    user = db.session.get(User, int(identity)) if identity else None
    if user is None:
        return {"groups": [], "next_race": next_race}

    groups = [
        {
            "id": g.id,
            "name": g.name,
            "currentSeason": g.currentSeason,
            "currentRace": g.currentRace,
        }
        for g in user.groups
    ]
    return {"groups": groups, "next_race": next_race}
