"""
Ergebnisabruf über FastF1.

check_for_results() ist der einzige Weg, auf dem Ergebnisse in die Datenbank kommen:
über run_updates() beim Serverstart, stündlich über den Scheduler und per CLI
(`flask --app app.app update-results`). Ein Rennen wird erst als beendet markiert,
wenn alle Daten geladen sind. Ergebnis, WM-Punkte und `finished` werden in einer
Transaktion gespeichert, deshalb kann nichts doppelt gezählt werden.
"""
import logging
from datetime import timedelta
from pathlib import Path

import fastf1
from fastf1.core import Session
from fastf1.exceptions import DataNotLoadedError

from app.database import db
from app.models import Season, Race
from app.model_creation import create_season, create_new_group
from app.route_config.home import current_season
from app.scoring import score_race
from app.seasons import load_schedule, start_next_season, sync_drivers, utc_now_naive

log = logging.getLogger(__name__)

CACHE_DIR = Path(__file__).resolve().parent.parent / "cache"
CACHE_DIR.mkdir(exist_ok=True)
fastf1.Cache.configure(cache_dir=str(CACHE_DIR))

FIRST_SEASON = 2026
RESULT_DELAY = timedelta(hours=3)  # Rennen dauert ~2h, dann etwas Puffer

LINEUP_WINDOW = timedelta(days=2)  # so lange vor dem ersten Qualifying nach dem Training suchen


def init_app() -> None:
    """Beim Serverstart: globale Gruppe und erste Saison anlegen, dann alles aktualisieren."""
    create_new_group(name="Global Group")  # macht nichts, wenn es sie schon gibt

    if Season.query.first() is None:
        schedule = load_schedule(FIRST_SEASON)
        if schedule is not None:
            create_season(FIRST_SEASON, schedule)
            db.session.commit()

    done = run_updates()
    if done:
        log.info("Aktualisiert: %s", ", ".join(done))


def run_updates() -> list[str]:
    """Ergebnisse, Fahrerfeld und Saisonwechsel. Kann beliebig oft aufgerufen werden."""
    done = check_for_results()
    while (season := start_next_season()) is not None:
        done.append(f"Saison {season.year} gestartet")
        done += check_for_results()
    update_lineup()
    return done


def update_lineup() -> None:
    """Vor dem ersten Rennen: das echte Fahrerfeld aus dem ersten Training übernehmen."""
    season = current_season()
    race = season.next_race if season else None
    if race is None or race.round != 1 or not race.deadline_quali:
        return
    if not race.deadline_quali - LINEUP_WINDOW <= utc_now_naive() <= race.deadline_race:
        return
    try:
        sync_drivers(load_session(season.year, race.round, "FP1"), season)
    except Exception:  # Training noch nicht gefahren oder Daten noch nicht da
        db.session.rollback()
        log.info("Fahrerfeld %s noch nicht verfügbar", season.year)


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

    sync_drivers(session, season)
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
