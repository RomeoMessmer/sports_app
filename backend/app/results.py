"""
Ergebnisabruf über FastF1.

check_for_results() ist der einzige Weg, auf dem Ergebnisse in die Datenbank kommen:
beim Serverstart (init_app), stündlich über den Scheduler und per CLI
(`flask --app app.app update-results`). Ein Rennen wird erst als beendet markiert,
wenn alle Daten geladen sind. Ergebnis, WM-Punkte und `finished` werden in einer
Transaktion gespeichert, deshalb kann nichts doppelt gezählt werden.
"""
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path

import fastf1
from fastf1.core import DriverResult, Session
from fastf1.exceptions import DataNotLoadedError
from sqlalchemy.exc import IntegrityError

from app.database import db
from app.models import Season, Race, Driver, DriverNumber, Team
from app.model_creation import create_season, create_new_group
from app.scoring import score_race

log = logging.getLogger(__name__)

CACHE_DIR = Path(__file__).resolve().parent.parent / "cache"
CACHE_DIR.mkdir(exist_ok=True)
fastf1.Cache.configure(cache_dir=str(CACHE_DIR))

FIRST_SEASON = 2026
RESULT_DELAY = timedelta(hours=3)  # Rennen dauert ~2h, dann etwas Puffer


def utc_now_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def init_app() -> None:
    """Beim Serverstart: globale Gruppe und Saisons anlegen, fällige Rennen auswerten."""
    create_new_group(name="Global Group")  # macht nichts, wenn es sie schon gibt

    year = FIRST_SEASON
    while Season.query.filter_by(year=year).first() is not None or season_published(year):
        if Season.query.filter_by(year=year).first() is None:
            create_season(year)
        year += 1

    done = check_for_results()
    if done:
        log.info("Ausgewertet: %s", ", ".join(done))


def season_published(year: int) -> bool:
    try:
        return not fastf1.get_event_schedule(year).empty
    except Exception:  # Kalender (noch) nicht abrufbar
        return False


def check_for_results() -> list[str]:
    """Wertet alle fälligen Rennen aus. Kann beliebig oft aufgerufen werden."""
    now = utc_now_naive()
    due = (
        Race.query.filter(
            Race.finished.is_(False),
            Race.deadline_race.isnot(None),
            Race.deadline_race <= now - RESULT_DELAY,
        )
        .order_by(Race.season, Race.round)
        .all()
    )

    done = []
    for race in due:
        season = db.session.get(Season, race.season)
        try:
            result = fetch_result(season, race)
        except Exception:
            # z. B. Daten noch nicht veröffentlicht oder F1-Login fehlgeschlagen:
            # Rennen bleibt offen, der nächste Lauf versucht es erneut
            db.session.rollback()
            log.exception("Ergebnis %s Runde %s nicht abrufbar", season.year, race.round)
            continue
        if result is None:
            continue

        standings = dict(season.standings or {})  # neues Objekt, sonst erkennt SQLAlchemy die Änderung nicht
        for driver, points in result["points"].items():
            standings[driver] = standings.get(driver, 0) + points
        season.standings = standings
        race.result = result
        race.finished = True
        db.session.commit()

        score_race(race)
        done.append(f"{season.year} Runde {race.round}")
    return done


def fetch_result(season: Season, race: Race) -> dict | None:
    """Lädt alle Daten eines Wochenendes. Fahrer werden als Startnummer (String) gespeichert."""
    session = load_session(season.year, race.round, "R", laps=True)
    if session.results is None or session.results.empty:
        return None

    add_new_drivers(session, season)
    order = finishing_order(session)
    fastest_lap, pit_strategies = lap_data(session)

    result = {
        "top10": order[:10],
        "results": order,
        "pole": winner(load_session(season.year, race.round, "Q")),
        "fastest_lap": fastest_lap,  # None, wenn keine Rundenzeiten verfügbar sind
        "pit_strategies": pit_strategies,
        "points": points_by_driver(session),
    }

    if race.is_sprint:
        sprint = load_session(season.year, race.round, "S")
        result["sprint_results"] = finishing_order(sprint)
        result["sprint_pole"] = winner(load_session(season.year, race.round, "SQ"))
        for driver, points in points_by_driver(sprint).items():
            result["points"][driver] = result["points"].get(driver, 0) + points

    return result


def load_session(year: int, round_nr: int, kind: str, laps: bool = False) -> Session:
    session = fastf1.get_session(year, round_nr, kind)
    session.load(laps=laps, telemetry=False, weather=False, messages=False)
    return session


def finishing_order(session: Session) -> list[str]:
    return [str(n) for n in session.results.sort_values("Position")["DriverNumber"]]


def winner(session: Session) -> str | None:
    order = finishing_order(session)
    return order[0] if order else None


def points_by_driver(session: Session) -> dict[str, float]:
    points = session.results["Points"].fillna(0)
    return {str(n): float(p) for n, p in zip(session.results["DriverNumber"], points)}


def lap_data(session: Session) -> tuple[str | None, list[list[str]]]:
    """Schnellste Runde und gefahrene Strategien – beides fehlt, wenn es keine Rundendaten gibt."""
    try:
        laps = session.laps
    except DataNotLoadedError:
        return None, []
    fastest = laps.pick_fastest()
    fastest_driver = str(fastest["DriverNumber"]) if fastest is not None and not fastest.empty else None
    return fastest_driver, strategies(laps)


def strategies(laps) -> list[list[str]]:
    """Gefahrene Reifenfolgen, z. B. [["MEDIUM", "HARD"], ...] – ohne Duplikate."""
    seen = set()
    for _, driver_laps in laps.groupby("DriverNumber"):
        stints = (
            driver_laps.dropna(subset=["Stint", "Compound"])
            .groupby("Stint")["Compound"].first()
            .tolist()
        )
        if stints:
            seen.add(tuple(stints))
    return [list(s) for s in sorted(seen)]


def add_new_drivers(session: Session, season: Season) -> None:
    """Legt Fahrer, Teams und Startnummern an, die es in dieser Saison noch nicht gibt."""
    for number in session.drivers:
        info = session.get_driver(number)
        driver = Driver.query.filter_by(name=info.FullName).first()
        entry = DriverNumber.query.filter_by(season_id=season.id, number=str(number)).first()
        if entry is not None:
            continue
        try:
            if driver is None:
                driver = Driver(name=info.FullName, headshot_url=info.HeadshotUrl, code=info.Abbreviation)
                db.session.add(driver)
            db.session.add(DriverNumber(
                driver=driver, season=season, number=str(info.DriverNumber), team=get_or_create_team(info),
            ))
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            log.warning("Fahrer %s (%s) konnte nicht angelegt werden", info.FullName, number)


def get_or_create_team(driver: DriverResult) -> Team:
    team = Team.query.filter_by(name=driver.TeamName).first()
    if team is None:
        team = Team(name=driver.TeamName, team_color=driver.TeamColor)
        db.session.add(team)
    return team
