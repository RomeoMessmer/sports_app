import fastf1
from flask import Blueprint
from flask_jwt_extended import current_user, get_jwt_identity

from backend.app.database import db
from backend.app.models import Season, User, Race
home_bp = Blueprint("home", __name__, url_prefix="/home")

@home_bp.get("/")
def get_home_data():
    user = db.session.get(User, int(get_jwt_identity()))
    if user is None:
        return {"error": "User nicht gefunden"}, 404

    groups = [
        {
            "id": g.id,
            "name": g.name,
            "currentSeason": g.currentSeason,
            "currentRace": g.currentRace,
        }
        for g in user.groups
    ]

    return {"groups": groups, "next_race": Season.next_race}
