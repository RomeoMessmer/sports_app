from datetime import timedelta
from types import SimpleNamespace

import pandas as pd
import pytest

from app import results
from app.database import db
from app.models import Guess, Season
from conftest import DRIVERS, auth

ORDER = [number for _, _, number in DRIVERS]
POINTS = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1, 0, 0]


def session(order=ORDER, official=True, positions=True, name="Race"):
    """Wie eine geladene FastF1-Session. Nicht offiziell: keine DriverId, keine Punkte."""
    table = pd.DataFrame({
        "DriverNumber": order,
        "DriverId": [f"id{n}" if official else "" for n in order],
        "Position": [float(i + 1) if positions else None for i in range(len(order))],
        "Points": [float(p) if official else None for p in POINTS],
    })
    return SimpleNamespace(name=name, results=table)


@pytest.fixture
def weekend(data, monkeypatch):
    """Sprintwochenende, das gerade vorbei ist. Die Sessions lassen sich im Test austauschen."""
    race = data["race"]
    race.deadline_race = results.utc_now_naive() - timedelta(hours=4)
    db.session.add(Guess(user_id=data["member"].id, race_id=race.id, group_id=data["group"].id,
                         season_id=race.season, completed=True,
                         race_guess={"top10": ORDER[:10], "pole": "4", "fastestLap": None, "pitStrategy": []}))
    db.session.commit()
    sessions = {"R": session(), "Q": session(["4"] + [n for n in ORDER if n != "4"]),
                "S": session(), "SQ": session(["16"] + [n for n in ORDER if n != "16"], official=False)}
    monkeypatch.setattr(results, "load_session", lambda year, nr, kind, **_: sessions[kind])
    monkeypatch.setattr(results, "lap_data", lambda _: ("1", [["MEDIUM", "HARD"]]))
    monkeypatch.setattr(results, "sync_drivers", lambda *_: None)
    return {**data, "sessions": sessions, "season": db.session.get(Season, race.season)}


@pytest.mark.parametrize("kind, broken", [
    ("R", session(official=False)), ("Q", session(official=False)), ("S", session(official=False)),
    ("SQ", session(official=False, positions=False, name="Sprint Qualifying")),
])
def test_race_stays_open_until_everything_is_official(weekend, kind, broken):
    good = weekend["sessions"][kind]
    weekend["sessions"][kind] = broken
    assert results.check_for_results() == []
    assert weekend["race"].finished is False and weekend["race"].result is None

    weekend["sessions"][kind] = good
    assert results.check_for_results() == ["2026 Runde 1"]
    result = weekend["race"].result
    assert (result["pole"], result["sprint_pole"]) == ("4", "16")
    assert weekend["season"].standings["1"] == 50  # Rennen und Sprint


def test_reload_corrects_result_standings_and_points(app, client, weekend):
    results.check_for_results()
    race, season = weekend["race"], weekend["season"]
    race.result = {**race.result, "pole": "1", "dod": "16", "points": {n: 0.0 for n in ORDER}}
    season.standings = {}
    db.session.commit()

    run = app.test_cli_runner().invoke(args=["reload-results", "2026", "1"])
    assert run.output == "Runde 1: pole, points korrigiert\n"
    assert (race.result["pole"], race.result["dod"]) == ("4", "16")  # Driver of the Day bleibt
    assert season.standings["1"] == 50
    assert weekend["group"].standings[0]["points"] == 1000 + 25 + 18 + 12
    page = client.get(f"/groups/{weekend['group'].id}/season_comparison", headers=auth(weekend["member"])).get_json()
    assert page["real"]["1"] == 50

    assert app.test_cli_runner().invoke(args=["reload-results", "2026"]).output == "Runde 1: unverändert\n"
    weekend["sessions"]["R"] = session(official=False)
    run = app.test_cli_runner().invoke(args=["reload-results", "2026"])
    assert run.output == "Runde 1: nicht geändert, Rennergebnis noch nicht offiziell\n"
    assert season.standings["1"] == 50
