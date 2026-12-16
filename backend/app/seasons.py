"""
Saisonwechsel und Fahrerfeld.

Season.finished bedeutet: abgeschlossen, die App zeigt die nächste Saison. Nach dem letzten
Rennen bleibt die alte Saison mit Endstand und Statistik noch sichtbar. Erst PREVIEW vor dem
ersten neuen Rennen legt start_next_season() die neue an und setzt die Gruppentabellen zurück.
"""
import logging
from datetime import datetime, timedelta, timezone

import fastf1
from fastf1.core import DriverResult, Session
from sqlalchemy.exc import IntegrityError

from app.database import db
from app.model_creation import create_season
from app.models import Driver, DriverNumber, Group, Guess, Race, Season, Team
from app.route_config.home import current_season
from app.scoring import update_group

log = logging.getLogger(__name__)

PREVIEW = timedelta(days=30)


def utc_now_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def load_schedule(year: int):
    """Rennkalender, oder None, solange er nicht (mit allen Uhrzeiten) veröffentlicht ist."""
    try:
        schedule = fastf1.get_event_schedule(year, include_testing=False)
    except Exception:
        log.warning("Kalender %s nicht abrufbar", year)
        return None
    if schedule.empty or schedule[["Session4DateUtc", "Session5DateUtc"]].isna().any().any():
        return None
    return schedule


def start_next_season() -> Season | None:
    """Wechselt in die nächste Saison, sobald sie ansteht. Alles in einer Transaktion."""
    old = current_season()
    if old is None:
        return None
    now = utc_now_naive()
    last_race = db.session.query(db.func.max(Race.deadline_race)).filter(Race.season == old.id).scalar()
    if last_race is None or last_race > now:
        return None  # Saison läuft noch, kein Abruf nötig

    year = old.year + 1
    schedule = load_schedule(year)
    if schedule is None or schedule["Session5DateUtc"].min() - PREVIEW > now:
        return None

    new = Season.query.filter_by(year=year).first() or create_season(year, schedule)
    copy_drivers(old, new)
    old.finished = True
    db.session.flush()
    for group in Group.query.all():
        update_group(group, new.id)
    db.session.commit()
    return new


def copy_drivers(old: Season, new: Season) -> None:
    """
    Übernimmt das Fahrerfeld des letzten Rennens, damit man schon vor dem ersten Rennen tippen
    kann. sync_drivers() korrigiert es, sobald das echte Feld der neuen Saison bekannt ist.
    """
    if DriverNumber.query.filter_by(season_id=new.id).first() is not None:
        return
    last_race = Race.query.filter_by(season=old.id, finished=True).order_by(Race.round.desc()).first()
    field = (last_race.result or {}).get("results") if last_race else None
    for entry in DriverNumber.query.filter_by(season_id=old.id).all():
        if not field or entry.number in field:
            db.session.add(DriverNumber(
                driver_id=entry.driver_id, season_id=new.id, number=entry.number, team_id=entry.team_id,
            ))


# --------------------------------------------------------------------------- #
# Fahrerfeld mit FastF1 abgleichen
# --------------------------------------------------------------------------- #


def sync_drivers(session: Session, season: Season) -> None:
    """Gleicht Fahrer, Startnummern und Teams der Saison mit einer Session ab."""
    try:
        _sync_drivers(session, season)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        log.exception("Fahrerfeld %s konnte nicht abgeglichen werden", season.year)


def _sync_drivers(session: Session, season: Season) -> None:
    lineup = {}  # Startnummer -> (Fahrer, Team)
    for number in session.drivers:
        info = session.get_driver(number)
        lineup[str(number)] = (get_or_create_driver(info), get_or_create_team(info))
    if not lineup:
        return
    db.session.flush()  # neue Fahrer brauchen eine ID

    number_of = {driver.id: number for number, (driver, _) in lineup.items()}
    entries = DriverNumber.query.filter_by(season_id=season.id).all()
    renumbered = {
        entry.number: number_of[entry.driver_id] for entry in entries
        if number_of.get(entry.driver_id, entry.number) != entry.number
    }
    # Vor dem ersten Ergebnis ist das Feld nur aus dem Vorjahr kopiert: Wer nicht mehr fährt,
    # fällt raus, außer jemand hat ihn schon getippt
    preliminary = Race.query.filter_by(season=season.id, finished=True).first() is None
    guessed = guessed_numbers(season) if preliminary else set()

    for entry in entries:
        changed = entry.number in renumbered
        taken = entry.number in lineup and lineup[entry.number][0].id != entry.driver_id
        left = preliminary and entry.driver_id not in number_of and entry.number not in guessed
        if changed or taken or left:
            db.session.delete(entry)
    db.session.flush()  # erst löschen, sonst kollidieren getauschte Nummern

    existing = {e.driver_id: e for e in DriverNumber.query.filter_by(season_id=season.id)}
    for number, (driver, team) in lineup.items():
        if driver.id in existing:
            existing[driver.id].team = team or existing[driver.id].team
        else:
            db.session.add(DriverNumber(driver_id=driver.id, season_id=season.id, number=number, team=team))

    if renumbered:
        for guess in open_guesses(season):
            guess.race_guess = renumber_race_guess(guess.race_guess, renumbered)
            guess.sprint_guess = renumber_sprint_guess(guess.sprint_guess, renumbered)


def known(value) -> str | None:
    """FastF1 liefert fehlende Angaben als "", NaN oder als Text wie "None None"."""
    text = str(value).strip()
    return None if not text or {"None", "nan"} & set(text.split()) else text


def get_or_create_driver(info: DriverResult) -> Driver:
    code = known(info.Abbreviation) or str(info.DriverNumber)
    name = known(info.FullName)
    # Über das Kürzel, falls sich nur die Schreibweise des Namens geändert hat
    driver = ((Driver.query.filter_by(name=name).first() if name else None)
              or Driver.query.filter_by(code=code).first())
    if driver is None:
        driver = Driver(name=name or code, headshot_url=known(info.HeadshotUrl), code=code)
        db.session.add(driver)
    elif name and driver.name == driver.code:
        driver.name = name  # beim ersten Mal fehlte der Name noch
    return driver


def get_or_create_team(info: DriverResult) -> Team | None:
    name = known(info.TeamName)
    if name is None:
        return None
    team = Team.query.filter_by(name=name).first()
    if team is None:
        team = Team(name=name, team_color=known(info.TeamColor))
        db.session.add(team)
    return team


def open_guesses(season: Season) -> list[Guess]:
    """Tipps für noch nicht ausgewertete Rennen."""
    return (
        Guess.query.join(Race, Race.id == Guess.race_id)
        .filter(Race.season == season.id, Race.finished.is_(False))
        .all()
    )


def guessed_numbers(season: Season) -> set[str]:
    numbers = set()
    for guess in open_guesses(season):
        race, sprint = guess.race_guess or {}, guess.sprint_guess or {}
        numbers.update(race.get("top10") or [])
        numbers.update(race.get(key) for key in ("pole", "fastestLap", "dod"))
        numbers.update(sprint.get(key) for key in ("pole", "overperformer", "underperformer"))
        numbers.update(driver for _, driver in (sprint.get("picks") or {}).values())
    return numbers - {None}


def renumber_race_guess(guess: dict | None, numbers: dict[str, str]) -> dict | None:
    if not guess:
        return guess
    new = {**guess, "top10": [numbers.get(n, n) for n in guess.get("top10") or []]}
    for key in ("pole", "fastestLap", "dod"):
        if key in guess:
            new[key] = numbers.get(guess[key], guess[key])
    return new


def renumber_sprint_guess(guess: dict | None, numbers: dict[str, str]) -> dict | None:
    if not guess:
        return guess
    new = {**guess, "picks": {
        weight: [position, numbers.get(driver, driver)]
        for weight, (position, driver) in (guess.get("picks") or {}).items()
    }}
    for key in ("pole", "overperformer", "underperformer"):
        if key in guess:
            new[key] = numbers.get(guess[key], guess[key])
    return new
