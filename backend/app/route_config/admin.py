"""
Admin-API: Tipps bewerten, die sich nicht automatisch auswerten lassen.

- Bold Prediction: Bewertung pro Tipp
- Over-/Underperformer: Bewertung pro Fahrer, gilt für alle, die ihn getippt haben
- Driver of the Day: das echte Ergebnis pro Rennen, ausgewertet wird automatisch

Eine Bewertung ist True (richtig), False (falsch) oder None (noch offen).
"""
from collections import defaultdict
from functools import wraps

from flask import Blueprint, abort, request
from flask_jwt_extended import current_user, jwt_required

from app.database import db
from app.models import Group, Guess, Race, Season, User
from app.route_config.groups import code_to_number_map, drivers_of_season
from app.scoring import score_race

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

# Feld in guess.sprint_guess -> Feld in guess.judgments
PERFORMERS = {"overperformer": "sprint_overperformer", "underperformer": "sprint_underperformer"}


def admin_required(fn):
    """Prüft is_admin in der Datenbank, nicht im Token: ein Entzug wirkt sofort."""
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        if not current_user.is_admin:
            abort(403, description="Nur für Admins")
        return fn(*args, **kwargs)
    return wrapper


@admin_bp.get("/races")
@admin_required
def get_races():
    """Alle beendeten Rennen, das neueste zuerst, mit Anzahl der offenen Bewertungen."""
    rows = (
        db.session.query(Race, Season)
        .join(Season, Season.id == Race.season)
        .filter(Race.finished.is_(True))
        .order_by(Season.year.desc(), Race.round.desc())
        .all()
    )
    guesses = defaultdict(list)
    for guess in Guess.query.filter(Guess.race_id.in_([race.id for race, _ in rows])):
        guesses[guess.race_id].append(guess)

    return {"races": [
        {
            "id": race.id,
            "year": season.year,
            "round": race.round,
            "name": race.get_race_name,
            "open": count_open(race, guesses[race.id]),
        }
        for race, season in rows
    ]}


@admin_bp.get("/races/<int:race_id>")
@admin_required
def get_race(race_id):
    return serialize_race_judgments(get_finished_race(race_id))


@admin_bp.put("/races/<int:race_id>/judgments")
@admin_required
def put_judgments(race_id):
    """
    Speichert Bewertungen und wertet das Rennen neu aus. Nicht genannte Felder bleiben unverändert.

        {"dotd": "LEC",
         "bold": {"<guess_id>": true},
         "overperformer": {"GAS": false}, "underperformer": {"HUL": null}}
    """
    race = get_finished_race(race_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, description="Ungültiges Format")

    codes = code_to_number_map(race.season)
    to_code = {number: code for code, number in codes.items()}
    guesses = Guess.query.filter_by(race_id=race.id).all()

    # Erst alles prüfen, dann schreiben
    dotd = data.get("dotd")
    if dotd is not None and (not isinstance(dotd, str) or dotd not in codes):
        abort(400, description="Driver of the Day ungültig")

    bold = read_verdicts(data, "bold", {str(g.id) for g in guesses if bold_text(g)})
    performers = {
        field: read_verdicts(data, field, {performer(g, field, to_code) for g in guesses} - {None})
        for field in PERFORMERS
    }

    for guess in guesses:
        if str(guess.id) in bold:
            set_verdict(guess, "bold_prediction", bold[str(guess.id)])
        for field, key in PERFORMERS.items():
            driver = performer(guess, field, to_code)
            if driver in performers[field]:
                set_verdict(guess, key, performers[field][driver])

    if "dotd" in data:
        # neues Objekt zuweisen, sonst erkennt SQLAlchemy die Änderung nicht
        result = {k: v for k, v in race.result.items() if k != "dod"}
        if dotd is not None:
            result["dod"] = codes[dotd]
        race.result = result

    score_race(race)  # speichert auch die Bewertungen
    return serialize_race_judgments(race)


# --------------------------------------------------------------------------- #
# Hilfsfunktionen
# --------------------------------------------------------------------------- #


def get_finished_race(race_id: int) -> Race:
    race = db.get_or_404(Race, race_id)
    if not race.finished or not race.result:
        abort(400, description="Das Rennen ist noch nicht ausgewertet")
    return race


def read_verdicts(data: dict, field: str, allowed: set[str]) -> dict[str, bool | None]:
    verdicts = data.get(field) or {}
    if not isinstance(verdicts, dict) or not verdicts.keys() <= allowed:
        abort(400, description=f"{field}: unbekannter Tipp")
    if not all(v is None or isinstance(v, bool) for v in verdicts.values()):
        abort(400, description=f"{field}: Bewertung muss true, false oder null sein")
    return verdicts


def set_verdict(guess: Guess, key: str, value: bool | None) -> None:
    judgments = {k: v for k, v in (guess.judgments or {}).items() if k != key}
    if value is not None:
        judgments[key] = value
    guess.judgments = judgments


def verdict(guess: Guess, key: str) -> bool | None:
    return (guess.judgments or {}).get(key)


def bold_text(guess: Guess) -> str | None:
    return (guess.race_guess or {}).get("boldPrediction")


def performer(guess: Guess, field: str, to_code: dict[str, str]) -> str | None:
    number = (guess.sprint_guess or {}).get(field)
    return to_code.get(number, number)


def performer_verdicts(guesses: list[Guess], field: str) -> dict[str, bool | None]:
    """Startnummer -> Bewertung. Widersprechen sich die Tipps (z. B. per CLI bewertet), gilt sie als offen."""
    found = defaultdict(set)
    for guess in guesses:
        driver = (guess.sprint_guess or {}).get(field)
        if driver:
            found[driver].add(verdict(guess, PERFORMERS[field]))
    return {driver: values.pop() if len(values) == 1 else None for driver, values in found.items()}


def count_open(race: Race, guesses: list[Guess]) -> int:
    count = sum(1 for g in guesses if bold_text(g) and verdict(g, "bold_prediction") is None)
    for field in PERFORMERS:
        count += sum(1 for v in performer_verdicts(guesses, field).values() if v is None)
    if not (race.result or {}).get("dod") and any((g.race_guess or {}).get("dod") for g in guesses):
        count += 1
    return count


def serialize_race_judgments(race: Race):
    drivers = drivers_of_season(db.session.get(Season, race.season))
    to_code = {str(dn.number): d.code for d, dn in drivers}
    rows = (
        db.session.query(Guess, User, Group)
        .join(User, User.id == Guess.user_id)
        .join(Group, Group.id == Guess.group_id)
        .filter(Guess.race_id == race.id)
        .order_by(Group.name, User.username)
        .all()
    )
    guesses = [guess for guess, _, _ in rows]

    def performers(field):
        return [
            {
                "driver": to_code.get(number, number),
                "verdict": value,
                "pickedBy": sorted({
                    user.username for guess, user, _ in rows
                    if (guess.sprint_guess or {}).get(field) == number
                }),
            }
            for number, value in performer_verdicts(guesses, field).items()
        ]

    dod = race.result.get("dod")
    return {
        "id": race.id,
        "round": race.round,
        "name": race.get_race_name,
        "drivers": [{"code": d.code, "name": d.name} for d, _ in drivers],
        "dotd": to_code.get(dod, dod),
        "guesses": [
            {
                "id": guess.id,
                "group": group.name,
                "username": user.username,
                "boldPrediction": bold_text(guess),
                "verdict": verdict(guess, "bold_prediction"),
                "dotd": to_code.get((guess.race_guess or {}).get("dod"), (guess.race_guess or {}).get("dod")),
                "points": guess.points or 0,
            }
            for guess, user, group in rows if guess.race_guess or guess.sprint_guess
        ],
        "overperformers": performers("overperformer"),
        "underperformers": performers("underperformer"),
    }
