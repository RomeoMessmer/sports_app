from datetime import datetime, timezone

from flask import Blueprint, request, abort
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.security import check_password_hash

from app.database import db
from app.demo import is_demo
from app.limiter import current_user_id, limiter, was_rejected
from app.model_creation import create_new_group
from app.models import User, Group, Driver, Season, DriverNumber, Race, Guess, Track
from app.route_config.home import current_season
from app.scoring import CHAMPIONSHIP_BONUS, CHAMPIONSHIP_TOLERANCE, is_complete
from app.season_stats import group_statistics, seasons_with_statistics

group_bp = Blueprint("group", __name__, url_prefix="/groups")

# Das Frontend arbeitet mit Fahrerkürzeln ("VER") und Reifenbuchstaben ("M").
# Gespeichert und ausgewertet wird mit Startnummern ("1") und Reifennamen ("MEDIUM"),
# genau wie in den Ergebnissen von FastF1. Umgerechnet wird nur hier an der API-Grenze.
TYRES = {"S": "SOFT", "M": "MEDIUM", "H": "HARD", "I": "INTERMEDIATE", "W": "WET"}
TYRE_LETTERS = {name: letter for letter, name in TYRES.items()}

MAX_BOLD_LENGTH = 200


def utc_now_naive():
    """Deadlines liegen als naive UTC-Zeiten in der Datenbank."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso_utc(value: datetime | None):
    return value.replace(tzinfo=timezone.utc).isoformat() if value else None


def deadline_passed(deadline: datetime | None, now: datetime) -> bool:
    return deadline is not None and now >= deadline


def is_member(group: Group, user_id: int) -> bool:
    return any(u.id == user_id for u in group.users)


# --------------------------------------------------------------------------- #
# Gruppenseite
# --------------------------------------------------------------------------- #


@group_bp.get("/get_group_data")
@jwt_required()
def get_group_data():
    user_id = int(get_jwt_identity())
    group_id = request.args.get("group_id", type=int)
    group = db.session.get(Group, group_id) if group_id is not None else None
    if group is None:
        return {"message": "Gruppe nicht gefunden"}, 404
    if not is_member(group, user_id):
        return {"message": "Du bist kein Mitglied dieser Gruppe"}, 403

    season = current_season()
    next_race = season.next_race if season else None
    to_code = number_to_code_map(season.id) if season else {}

    next_race_data = None
    if next_race is not None:
        track = db.session.get(Track, next_race.track)
        guess = Guess.query.filter_by(user_id=user_id, race_id=next_race.id, group_id=group.id).first()
        deadline = get_next_deadline(next_race)
        next_race_data = {
            "round": next_race.round,
            "name": track.name,
            "deadline": iso_utc(deadline),
            "locked": deadline is None,
            "myBet": race_guess_for_client(guess.race_guess, to_code)["top10"]
                     if guess and guess.completed and guess.race_guess else None,
            "betStatus": get_bet_status(next_race, group),
        }

    return {
        "id": group.id,
        "name": group.name,
        "memberCount": len(group.users),
        "season": season.year if season else None,
        "hasStatistics": bool(seasons_with_statistics(group)),
        "nextRace": next_race_data,
        "lastRaces": get_last_race_guesses(group.id, season.id, to_code) if season else [],
        "standings": group.standings or [],
        "users": [serialize_user(user) for user in group.users],
    }, 200


def serialize_user(user: User):
    return {
        "id": user.id,
        "username": user.username,
    }


def serialize_guess(guess: Guess, to_code: dict[str, str]):
    race_guess = race_guess_for_client(guess.race_guess, to_code)
    return {
        "userId": guess.user_id,
        "raceId": guess.race_id,
        "groupId": guess.group_id,
        "fastestLap": race_guess["fastestLap"],
        "pole": race_guess["pole"],
        "pitStrategy": race_guess["pitStrategy"],
        "points": guess.points or 0,
        "picks": race_guess["top10"],
    }


def get_bet_status(race: Race, group: Group):
    """Vor dem Tippschluss nur, WER schon getippt hat, nicht WAS."""
    done = {
        g.user_id
        for g in Guess.query.filter_by(race_id=race.id, group_id=group.id, completed=True)
    }
    return [{"id": user.id, "hasBet": user.id in done} for user in group.users]


def get_last_race_guesses(group_id: int, season_id: int, to_code: dict[str, str]):
    past_races = []
    races = Race.query.filter_by(season=season_id, finished=True).order_by(Race.round).all()
    for race in races:
        result = race.result or {}
        guesses = Guess.query.filter_by(race_id=race.id, group_id=group_id).all()
        past_races.append({
            "round": race.round,
            "name": race.get_race_name,
            "pole": to_code.get(result.get("pole"), result.get("pole")) or "TBD",
            "fastestLap": to_code.get(result.get("fastest_lap"), result.get("fastest_lap")) or "TBD",
            "bets": [serialize_guess(g, to_code) for g in guesses if g.race_guess],
            "result": [to_code.get(n, n) for n in result.get("top10") or []],
        })
    return past_races


def get_next_deadline(race: Race):
    """Die nächste noch offene Deadline des Wochenendes, None wenn alles gesperrt ist."""
    now = utc_now_naive()
    deadlines = [race.deadline_quali, race.deadline_race]
    if race.is_sprint:
        deadlines = [race.deadline_sprint_quali, race.deadline_sprint] + deadlines
    return next((d for d in deadlines if d is not None and d > now), None)


# --------------------------------------------------------------------------- #
# Gruppen anlegen und beitreten
# --------------------------------------------------------------------------- #


@group_bp.get("/all_groups")
@jwt_required()
def get_all_groups():
    user_id = int(get_jwt_identity())
    groups = [
        {
            "id": g.id,
            "name": g.name,
            "password": bool(g.password),
            "members": len(g.users),
        }
        for g in Group.query.all()
        if not is_member(g, user_id)
    ]
    return {"groups": groups}, 200


@group_bp.get("/ranking")
@jwt_required()
def get_ranking():
    """
    Weltweite Rangliste: alle Spieler aller Gruppen. Wer in mehreren Gruppen tippt, steht
    mehrfach drin. Bei gleichen Punkten teilen sich Spieler den Platz (1, 1, 3).
    """
    season = current_season()
    entries = []
    for group in Group.query.options(db.selectinload(Group.users)).all():
        points = {s["user_id"]: s["points"] for s in group.standings or []}
        entries += [
            {"userId": u.id, "username": u.username, "groupId": group.id, "group": group.name,
             "points": points.get(u.id, 0)}  # nach der letzten Auswertung beigetreten: noch 0
            for u in group.users
        ]
    entries.sort(key=lambda e: (-e["points"], e["username"].lower(), e["group"].lower()))
    for index, entry in enumerate(entries):
        tied = index > 0 and entries[index - 1]["points"] == entry["points"]
        entry["rank"] = entries[index - 1]["rank"] if tied else index + 1
    return {"season": season.year if season else None, "entries": entries}


@group_bp.post("/new_group")
@jwt_required()
def create_group():
    user = db.session.get(User, int(get_jwt_identity()))
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip().lower()
    password = (data.get("password") or "").strip()
    if not name:
        return {"message": "Bitte gib einen Gruppennamen ein"}, 400
    group = create_new_group(name=name, password=password, user=user)
    if group is None:
        return {"message": "Der Gruppenname ist bereits vergeben"}, 400
    return {
        "id": group.id,
        "name": group.name,
        "standings": group.standings,
        "user_standings": group.user_standings,
        "users": [serialize_user(u) for u in group.users],
    }, 201


@group_bp.post("/join_group")
@limiter.limit("10 per hour", key_func=current_user_id, deduct_when=was_rejected)
@jwt_required()
def join_group():
    user = db.session.get(User, int(get_jwt_identity()))
    if user is None:
        return {"message": "Benutzer nicht gefunden"}, 404

    data = request.get_json(silent=True) or {}
    try:
        group_id = int(data.get("groupId"))
    except (TypeError, ValueError):
        return {"message": "Ungültige Gruppe"}, 400

    group = db.session.get(Group, group_id)
    if group is None:
        return {"message": "Gruppe nicht gefunden"}, 404

    if user in group.users:
        return {"message": "Du bist schon Mitglied", "groupId": group.id}, 200

    if group.password:
        password = (data.get("password") or "").strip()
        if not check_password_hash(group.password, password):
            return {"message": "Das Gruppenpasswort ist falsch"}, 403

    group.users.append(user)
    standings = list(group.standings or [])

    if not any(s["user_id"] == user.id for s in standings):
        standings.append({
            "user_id": user.id,
            "username": user.username,
            "points": 0,
            "last_race_points": 0,
        })

    group.standings = standings
    db.session.commit()
    return {"message": "Du bist der Gruppe beigetreten", "groupId": group.id}, 201


@group_bp.get('/get_users_groups')
@jwt_required()
def get_users_groups():
    user = db.session.get(User, int(get_jwt_identity()))
    groups = [
        {
            "id": g.id,
            "name": g.name,
            "members": len(g.users)
        }
        for g in user.groups
    ]
    return {"groups": groups}


# --------------------------------------------------------------------------- #
# Fahrer und Tipps
# --------------------------------------------------------------------------- #


@group_bp.get('/get_drivers')
@jwt_required()
def get_drivers():
    season = current_season()
    if season is None:
        return {"drivers": []}
    drivers = [
        {
            "id": d.id,
            "name": d.name,
            "number": dn.number,
            "headshot_url": d.headshot_url,
            "code": d.code,
            "team": dn.team.name if dn.team else None,
            "teamColor": "#" + dn.team.team_color if dn.team and dn.team.team_color else None
        }
        for d, dn in drivers_of_season(season)
    ]
    return {"drivers": drivers}


def drivers_of_season(season: Season):
    return (
        db.session.query(Driver, DriverNumber)
        .join(DriverNumber, DriverNumber.driver_id == Driver.id)
        .filter(DriverNumber.season_id == season.id)
        .options(db.joinedload(DriverNumber.team))
        .order_by(Driver.name)
        .all()
    )


def code_to_number_map(season_id: int) -> dict[str, str]:
    """Fahrerkürzel -> Startnummer für eine Saison, z. B. {"VER": "1"}."""
    season = db.session.get(Season, season_id)
    return {d.code: str(dn.number) for d, dn in drivers_of_season(season)}


def number_to_code_map(season_id: int) -> dict[str, str]:
    """Startnummer -> Fahrerkürzel für eine Saison, z. B. {"1": "VER"}."""
    return {number: code for code, number in code_to_number_map(season_id).items()}


@group_bp.post("/post_guess")
@jwt_required()
def post_guess():
    """
    Speichert den Renn- und/oder Sprint-Tipp eines Users für eine Gruppe.

    Tippschluss: Der Renn-Tipp (inkl. Pole) ist ab dem Qualifying gesperrt,
    der Sprint-Tipp ab dem Sprint-Qualifying.
    """
    user_id = int(get_jwt_identity())
    data = (request.get_json(silent=True) or {}).get("racePrediction") or {}
    try:
        race_id = int(data.get("raceId"))
        group_id = int(data.get("groupId"))
    except (TypeError, ValueError):
        return {"message": "raceId und groupId fehlen"}, 400

    race = db.get_or_404(Race, race_id)
    group = db.get_or_404(Group, group_id)
    if not is_member(group, user_id):
        return {"message": "Du bist kein Mitglied dieser Gruppe"}, 403
    if race.finished:
        return {"message": "Das Rennen ist schon beendet"}, 400

    race_part = data.get("race")
    sprint_part = data.get("sprint") if race.is_sprint else None
    if not race_part and not sprint_part:
        return {"message": "Kein Tipp übermittelt"}, 400

    now = utc_now_naive()
    if race_part and deadline_passed(race.deadline_quali, now):
        return {"message": "Tippschluss für das Rennen ist vorbei"}, 403
    if sprint_part and deadline_passed(race.deadline_sprint_quali, now):
        return {"message": "Tippschluss für den Sprint ist vorbei"}, 403

    codes = code_to_number_map(race.season)
    race_guess = validate_race_guess(race_part, codes) if race_part else None
    sprint_guess = validate_sprint_guess(sprint_part, codes) if sprint_part else None

    guess = Guess.query.filter_by(user_id=user_id, race_id=race.id, group_id=group.id).first()
    if guess is None:
        guess = Guess(user_id=user_id, race_id=race.id, group_id=group.id, season_id=race.season)
        db.session.add(guess)

    if race_guess:
        if is_demo():  # freier Text eines Besuchers wäre für alle anderen sichtbar
            race_guess["boldPrediction"] = (guess.race_guess or {}).get("boldPrediction")
        guess.race_guess = race_guess
        guess.completed = True
    if sprint_guess:
        guess.sprint_guess = sprint_guess

    db.session.commit()
    return {"race": guess.race_guess, "sprint": guess.sprint_guess}, 201


@group_bp.get('/get_guess')
@jwt_required()
def get_guess():
    user_id = int(get_jwt_identity())
    race_id = request.args.get("race_id", type=int)
    group_id = request.args.get("group_id", type=int)
    guess = Guess.query.filter_by(user_id=user_id, race_id=race_id, group_id=group_id).first()
    if guess is None or not (guess.race_guess or guess.sprint_guess):
        return {"guess": None}

    to_code = number_to_code_map(guess.season_id)
    return {
        "guess": {
            "raceId": guess.race_id,
            "groupId": guess.group_id,
            "race": race_guess_for_client(guess.race_guess, to_code),
            "sprint": sprint_guess_for_client(guess.sprint_guess, to_code),
        }
    }


def race_guess_for_client(g: dict | None, to_code: dict[str, str]):
    if not g:
        return None
    return {
        "top10": [to_code.get(n, n) for n in g.get("top10") or []],
        "pole": to_code.get(g.get("pole"), g.get("pole")),
        "fastestLap": to_code.get(g.get("fastestLap"), g.get("fastestLap")),
        "pitStrategy": [TYRE_LETTERS.get(t, t) for t in g.get("pitStrategy") or []],
        "dod": to_code.get(g.get("dod"), g.get("dod")),
        "boldPrediction": g.get("boldPrediction"),
    }


def sprint_guess_for_client(g: dict | None, to_code: dict[str, str]):
    if not g:
        return None
    picks = sorted((g.get("picks") or {}).items(), key=lambda item: -int(item[0]))
    return {
        "pole": to_code.get(g.get("pole"), g.get("pole")),
        "overperformer": to_code.get(g.get("overperformer"), g.get("overperformer")),
        "underperformer": to_code.get(g.get("underperformer"), g.get("underperformer")),
        "picks": [
            {"weight": int(weight), "position": position, "driver": to_code.get(driver, driver)}
            for weight, (position, driver) in picks
        ],
    }


def validate_race_guess(g, codes: dict[str, str]):
    """Prüft einen Renn-Tipp und rechnet Kürzel/Reifenbuchstaben ins Speicherformat um."""
    if not isinstance(g, dict):
        abort(400, description="Renn-Tipp hat ein ungültiges Format")
    top10 = g.get("top10") or []
    if len(top10) != 10 or len(set(top10)) != 10 or not set(top10) <= codes.keys():
        abort(400, description="Top 10 ungültig")
    if g.get("pole") not in codes or g.get("fastestLap") not in codes:
        abort(400, description="Pole oder schnellste Runde ungültig")
    strategy = g.get("pitStrategy") or []
    if not 2 <= len(strategy) <= 6 or not set(strategy) <= TYRES.keys():
        abort(400, description="Strategie ungültig")

    # Driver of the Day und Bold Prediction sind freiwillig
    dod = g.get("dod") or None
    if dod is not None and dod not in codes:
        abort(400, description="Driver of the Day ungültig")
    bold = g.get("boldPrediction") or ""
    if not isinstance(bold, str) or len(bold.strip()) > MAX_BOLD_LENGTH:
        abort(400, description=f"Bold Prediction darf höchstens {MAX_BOLD_LENGTH} Zeichen lang sein")
    return {
        "top10": [codes[c] for c in top10],
        "pole": codes[g["pole"]],
        "fastestLap": codes[g["fastestLap"]],
        "pitStrategy": [TYRES[t] for t in strategy],
        "dod": codes[dod] if dod else None,
        "boldPrediction": bold.strip() or None,
    }


def validate_sprint_guess(g, codes: dict[str, str]):
    if not isinstance(g, dict):
        abort(400, description="Sprint-Tipp hat ein ungültiges Format")

    # Pole und Performer
    pole = g.get("pole")
    over = g.get("overperformer")
    under = g.get("underperformer")
    if not {pole, over, under} <= codes.keys():
        abort(400, description="Sprint-Pole oder Performer ungültig")
    if over == under:
        abort(400, description="Over- und Underperformer müssen verschiedene Fahrer sein")

    # Chips
    picks = g.get("picks")
    if not isinstance(picks, list) or len(picks) != 5:
        abort(400, description="Es müssen genau 5 Sprint-Tipps sein")

    weights, positions, drivers = [], [], []
    for p in picks:
        if not isinstance(p, dict):
            abort(400, description="Sprint-Tipp hat ein ungültiges Format")
        weights.append(p.get("weight"))
        positions.append(p.get("position"))
        drivers.append(p.get("driver"))

    if sorted(weights, key=str) != [1, 2, 3, 4, 5]:
        abort(400, description="Jeder Chip (1–5) muss genau einmal vergeben werden")

    if not all(isinstance(pos, int) and 1 <= pos <= len(codes) for pos in positions):
        abort(400, description="Ungültige Position")
    if len(set(positions)) != 5:
        abort(400, description="Jede Position darf nur einmal getippt werden")

    if not set(drivers) <= codes.keys() or len(set(drivers)) != 5:
        abort(400, description="Jeder Fahrer darf nur einmal getippt werden")

    return {
        "pole": codes[pole],
        "overperformer": codes[over],
        "underperformer": codes[under],
        # Format für die Auswertung: {"5": [position, startnummer], ...}
        "picks": {str(p["weight"]): [p["position"], codes[p["driver"]]] for p in picks},
    }


@group_bp.get("/<int:group_id>/season_comparison")
@jwt_required()
def season_comparison(group_id):
    user_id = int(get_jwt_identity())
    group = db.get_or_404(Group, group_id)
    if not is_member(group, user_id):
        abort(403)

    season = current_season()
    if season is None:
        abort(404, description="Keine laufende Saison")
    user_standings = group.user_standings or {}
    return {
        "season": season.year,
        "bonus": CHAMPIONSHIP_BONUS,
        "tolerance": CHAMPIONSHIP_TOLERANCE,
        "final": is_complete(season.id),  # erst dann zählt der Bonus in der Gruppentabelle
        "real": season.standings or {},
        "users": [
            {"id": u.id, "username": u.username, "standings": user_standings.get(str(u.id), {})}
            for u in group.users
        ],
    }


@group_bp.get("/<int:group_id>/statistics")
@jwt_required()
def get_statistics(group_id):
    group = db.get_or_404(Group, group_id)
    if not is_member(group, int(get_jwt_identity())):
        abort(403, description="Du bist kein Mitglied dieser Gruppe")

    seasons = seasons_with_statistics(group)
    year = request.args.get("season", type=int)
    if year is not None:
        season = next((s for s in seasons if s.year == year), None)
    else:  # vor dem ersten Rennen einer neuen Saison ist das noch die alte
        season = seasons[0] if seasons else current_season()
    if season is None:
        abort(404, description="Für diese Saison gibt es keine Statistik")
    return group_statistics(group, season)
