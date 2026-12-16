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
from app.demo import is_demo, reset_demo
from app.models import Season, Race
from app.model_creation import create_season, create_new_group
from app.route_config.home import current_season
from app.scoring import score_race
from app.seasons import load_schedule, start_next_season, sync_drivers, utc_now_naive

log = logging.getLogger(__name__)


class ResultsIncomplete(Exception):
    """Die offiziellen Ergebnisse sind noch nicht (vollständig) abrufbar."""


CACHE_DIR = Path(__file__).resolve().parent.parent / "cache"
CACHE_DIR.mkdir(exist_ok=True)
fastf1.Cache.configure(cache_dir=str(CACHE_DIR))

FIRST_SEASON = 2026
RESULT_DELAY = timedelta(hours=3)  # Rennen dauert ~2h, dann etwas Puffer

LINEUP_WINDOW = timedelta(days=2)  # so lange vor dem ersten Qualifying nach dem Training suchen


def init_app() -> None:
    """Beim Serverstart: globale Gruppe und erste Saison anlegen, dann alles aktualisieren."""
    if is_demo():
        reset_demo()
        return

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
    if is_demo():  # erfundene Rennen, es gibt nichts abzurufen
        reset_demo()
        return ["Demo zurückgesetzt"]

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
        except ResultsIncomplete as reason:
            db.session.rollback()
            log.warning("%s Runde %s: %s – nächster Versuch beim nächsten Lauf", season.year, race.round, reason)
            continue
        except Exception:
            # z. B. Daten noch nicht veröffentlicht oder F1-Login fehlgeschlagen:
            # Rennen bleibt offen, der nächste Lauf versucht es erneut
            db.session.rollback()
            log.exception("Ergebnis %s Runde %s nicht abrufbar", season.year, race.round)
            continue

        save_result(season, race, result)
        done.append(f"{season.year} Runde {race.round}")
    return done


def save_result(season: Season, race: Race, result: dict) -> None:
    """Speichert ein Ergebnis, berechnet die WM-Tabelle neu und wertet die Tipps aus."""
    race.result = result
    race.finished = True
    db.session.flush()
    season.standings = season_standings(season)
    db.session.commit()
    score_race(race)


def season_standings(season: Season) -> dict[str, float]:
    """Echte WM-Tabelle, immer komplett aus den Ergebnissen berechnet, nie aufaddiert."""
    standings = {}
    for race in Race.query.filter_by(season=season.id, finished=True):
        for driver, points in ((race.result or {}).get("points") or {}).items():
            standings[driver] = standings.get(driver, 0) + points
    return standings


def reload_result(season: Season, race: Race) -> list[str]:
    """
    Lädt das Ergebnis eines ausgewerteten Rennens neu, z. B. nach einer nachträglichen Strafe.
    Gibt die geänderten Felder zurück. Der Driver of the Day bleibt, den trägt der Admin ein.
    """
    old = race.result or {}
    new = fetch_result(season, race, update_drivers=False)
    if "dod" in old:
        new["dod"] = old["dod"]
    changed = [key for key in new if new[key] != old.get(key)]
    if changed:
        save_result(season, race, new)
    return changed


def fetch_result(season: Season, race: Race, update_drivers: bool = True) -> dict:
    """
    Lädt alle Daten eines Wochenendes. Fahrer werden als Startnummer (String) gespeichert.
    ResultsIncomplete, solange etwas davon noch nicht offiziell ist.
    """
    session = load_session(season.year, race.round, "R", laps=True)
    require_official(session, "Rennergebnis")
    qualifying = load_session(season.year, race.round, "Q")
    require_official(qualifying, "Qualifying")

    if update_drivers:
        sync_drivers(session, season)
    order = finishing_order(session)
    fastest_lap, pit_strategies = lap_data(session)

    result = {
        "top10": order[:10],
        "results": order,
        "pole": winner(qualifying),
        "fastest_lap": fastest_lap,  # None, wenn keine Rundenzeiten verfügbar sind
        "pit_strategies": pit_strategies,
        "points": points_by_driver(session),
    }

    if race.is_sprint:
        sprint = load_session(season.year, race.round, "S")
        require_official(sprint, "Sprint")
        result["sprint_results"] = finishing_order(sprint)
        # Das Sprint-Qualifying gibt es nur aus den Zeitdaten. Ohne Runden (und die Meldungen
        # über gestrichene Zeiten) kennt FastF1 keine Platzierung
        result["sprint_pole"] = winner(load_session(season.year, race.round, "SQ", laps=True, messages=True))
        for driver, points in points_by_driver(sprint).items():
            result["points"][driver] = result["points"].get(driver, 0) + points

    return result


def require_official(session: Session, name: str) -> None:
    """
    Direkt nach dem Rennen oder wenn der Ergebnisdienst (Ergast/Jolpica) nicht antwortet, liefert
    FastF1 ohne Fehler eine vorläufige Reihenfolge ohne WM-Punkte. Nur der Dienst setzt DriverId.
    """
    results = session.results
    if results is None or results.empty or not results["DriverId"].fillna("").ne("").any():
        raise ResultsIncomplete(f"{name} noch nicht offiziell")


def load_session(year: int, round_nr: int, kind: str, laps: bool = False, messages: bool = False) -> Session:
    session = fastf1.get_session(year, round_nr, kind)
    session.load(laps=laps, telemetry=False, weather=False, messages=messages)
    return session


def finishing_order(session: Session) -> list[str]:
    return [str(n) for n in session.results.sort_values("Position")["DriverNumber"]]


def winner(session: Session) -> str:
    first = session.results[session.results["Position"] == 1]
    if first.empty:
        raise ResultsIncomplete(f"{session.name}: keine Platzierungen")
    return str(first["DriverNumber"].iloc[0])


def points_by_driver(session: Session) -> dict[str, float]:
    points = session.results["Points"].fillna(0)  # fehlt nur bei einzelnen Fahrern, siehe require_official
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
