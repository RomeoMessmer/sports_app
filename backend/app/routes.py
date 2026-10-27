import json

import fastf1
from flask import request
from flask_jwt_extended import jwt_required, current_user

from app.calculation import score_weekend, calculate_standings_points
from app.database import db
from app.models import Season, Race, Guess, Group, User
from app.results import start_new_season, get_race_results


def register_routes(app):

    @app.route("/")
    def index():
        current_season = Season.query.filter(Season.finished == False).first()
        return calculate_standings_points(current_season)

    @app.route("/fetch_results")
    def fetch_results():
        events = fastf1.get_events_remaining()
        try:
            last_round_number = int(events.iloc[0]["RoundNumber"]) - 1
        except IndexError:
            last_round_number = 24
        year = (Season.query.filter(Season.finished == False)).all()
        races_to_be_inserted = (
            Race.query
            .filter(
                Race.finished == False,
                Race.round <= last_round_number
            )
            .all()
        )
        for race in races_to_be_inserted:
            results_data = get_race_results(year[0], race.round)
            race.result = json.dumps(results_data)
            race.finished = True
            db.session.commit()
        return "Success"

    @app.route("/start_new_season")
    @jwt_required()
    def start_season():
        return start_new_season(2025)

    @app.route("/get_guess")
    @jwt_required()
    def get_guess():
        data = request.get_json()

        user_id = data["user_id"]
        race_id = data["race_id"]
        group_id = data["group_id"]
        guess = Guess.query.filter(Guess.user_id == user_id, Guess.race_id == race_id, Guess.group_id == group_id).first()

        if guess is None:
            return {"data": None}, 404

        return {"data": guess.guess_data}

    @app.route("/post_guess", methods=["POST"])
    @jwt_required()
    def post_guess():
        data = request.get_json()

        user_id = data["user_id"]
        race_id = data["race_id"]
        group_id = data["group_id"]
        guess = json.dumps(data["guess"])

        new_guess = Guess(user_id=user_id, race_id=race_id, group_id=group_id, guess_data=guess)
        db.session.add(new_guess)
        db.session.commit()

        return {"data": new_guess.guess_data}

    @app.route("/get_group_data")
    @jwt_required()
    def get_group_data():
        data = request.get_json()

        group_id = data["group_id"]
        guess_group = Group.query.filter(Group.id == group_id).first()

        return {"name": guess_group.name, "standings": guess_group.standings, "user_count": len(guess_group.users)}

    @app.route("/create_new_group", methods=["POST"])
    @jwt_required()
    def create_new_group():
        data = request.get_json()

        name = data["name"]
        password = data["password"]

        user = User.query.filter(User.id == current_user.id).first()
        current_season = Season.query.filter(Season.finished == False).first()
        current_race = Race.query.filter(Race.finished == False).first()
        current_race = 24 if current_race is None else current_race.id
        new_group = Group(name=name, password=password, currentSeason=current_season.id, currentRace=current_race, standings=json.dumps({}), user_standings=json.dumps({}))
        db.session.add(new_group)

        new_group.users.append(user)
        standings = json.loads(new_group.standings)
        user_standings = json.loads(new_group.user_standings)
        standings[current_user.id] = 0
        user_standings[current_user.id] = json.dumps({})
        new_group.standings = json.dumps(standings)
        new_group.user_standings = json.dumps(user_standings)

        db.session.commit()

        return {"name": new_group.name}

    @app.route("/join_group", methods=["POST"])
    @jwt_required()
    def join_group():
        data = request.get_json()

        group_id = data["group_id"]
        user_id = data["user_id"]
        password = data.get("password")

        user = User.query.filter(User.id == user_id).first()
        group = Group.query.filter(Group.id == group_id).first()

        if group is None or password != group.password:
            return {"error": "Invalid group or password"}, 403

        group.users.append(user)
        standings = json.loads(group.standings)
        user_standings = json.loads(group.user_standings)
        standings[user_id] = 0
        user_standings[user_id] = json.dumps({})
        group.standings = json.dumps(standings)
        group.user_standings = json.dumps(user_standings)

        db.session.commit()

        return "User joined"

    @app.route("/get_guess_results", methods=["POST"])
    @jwt_required()
    def get_guess_results():
        data = request.get_json(silent=True) or {}
        judgments = data.get("judgments", {})
        return score_weekend(judgments)

    @app.route("/get_standings")
    def get_standings():
        current_season = Season.query.filter(Season.finished == False).first()
        return calculate_standings_points(current_season)

    @app.route("/get_user_groups")
    @jwt_required()
    def get_user_groups():
        user = User.query.filter(User.id == current_user.id).first()
        return json.dumps(user.groups)

