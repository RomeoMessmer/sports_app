from datetime import timedelta
from types import SimpleNamespace

import pandas as pd
import pytest

from app import results, seasons
from app.database import db
from app.models import Driver, DriverNumber, Group, Guess, Race, Season, Team
from app.route_config.home import current_season
from app.scoring import score_race
from conftest import DRIVERS, auth

TOP10 = [number for _, _, number in DRIVERS[:10]]


def calendar(first_race, sprint=False):
    """Zwei Rennen im Format von fastf1.get_event_schedule()."""
    rows = []
    for i in range(2):
        race = pd.Timestamp(first_race) + pd.Timedelta(days=7 * i)
        rows.append({
            "RoundNumber": i + 1, "EventName": f"Grand Prix {i + 1}", "Country": "Land", "Location": f"Stadt {i + 1}",
            "Session2": "Sprint Qualifying" if sprint else "Practice 2",
            "Session2DateUtc": race - pd.Timedelta(days=2), "Session3DateUtc": race - pd.Timedelta(days=1, hours=4),
            "Session4DateUtc": race - pd.Timedelta(days=1), "Session5DateUtc": race,
        })
    return pd.DataFrame(rows)


def fp1(*drivers):
    """Wie eine FastF1-Session: (Kürzel, Name, Nummer, Team)"""
    infos = {number: SimpleNamespace(Abbreviation=code, FullName=name, TeamName=team, TeamColor="000000",
                                     HeadshotUrl=None, DriverNumber=number) for code, name, number, team in drivers}
    return SimpleNamespace(drivers=list(infos), get_driver=infos.get)


@pytest.fixture
def schedule(monkeypatch):
    """Setzt den Kalender des Folgejahres, ohne Netzwerk."""
    calls = []

    def set_schedule(table):
        def load(year, **_):
            calls.append(year)
            return table if year == 2027 else pd.DataFrame()
        monkeypatch.setattr(seasons.fastf1, "get_event_schedule", load)
        return calls
    return set_schedule


@pytest.fixture
def over(data):
    """2026 ist gefahren, member hat 25 Punkte für den Sieger und steht in der Tabelle."""
    race, now = data["race"], seasons.utc_now_naive()
    race.deadline_race, race.deadline_quali = now - timedelta(days=60), now - timedelta(days=61)
    race.finished = True
    race.result = {"top10": TOP10, "results": TOP10, "pole": "1", "points": {"1": 25}}
    guess = Guess(user_id=data["member"].id, race_id=race.id, group_id=data["group"].id, season_id=race.season,
                  completed=True, race_guess={"top10": ["1"] + ["99"] * 9, "boldPrediction": "Regen"})
    db.session.add(guess)
    db.session.commit()
    score_race(race)
    assert data["group"].standings[0]["points"] == 25
    return {**data, "guess": guess, "now": now}


def switch(over, schedule, **kwargs):
    schedule(calendar(over["now"] + timedelta(days=20), **kwargs))
    assert results.run_updates() == ["Saison 2027 gestartet"]
    return current_season()


def test_final_standings_stay_until_the_new_season_is_near(over, schedule):
    for table in (pd.DataFrame(), calendar(over["now"] + timedelta(days=31))):
        schedule(table)
        assert results.run_updates() == []
        assert current_season().year == 2026
    incomplete = calendar(over["now"] + timedelta(days=20))
    incomplete.loc[1, "Session4DateUtc"] = pd.NaT
    schedule(incomplete)
    assert results.run_updates() == []
    assert Season.query.count() == 1
    assert over["group"].standings[0]["points"] == 25


def test_running_season_does_not_ask_for_the_next_calendar(data, schedule):
    calls = schedule(calendar(seasons.utc_now_naive() + timedelta(days=20)))
    assert seasons.start_next_season() is None
    assert calls == []


def test_switch_creates_races_drivers_and_empty_standings(client, over, schedule):
    season = switch(over, schedule, sprint=True)
    assert (season.year, season.number_of_races, season.number_of_sprints) == (2027, 2, 2)
    assert Season.query.filter_by(year=2026).one().finished is True
    assert over["group"].standings == [
        {"user_id": over["member"].id, "username": "member", "points": 0, "championship_bonus": None,
         "last_race_points": 0}]
    assert results.run_updates() == []  # kein zweites Mal

    headers = auth(over["member"])
    group = client.get(f"/groups/get_group_data?group_id={over['group'].id}", headers=headers).get_json()
    assert (group["season"], group["nextRace"]["name"], group["lastRaces"]) == (2027, "Grand Prix 1", [])
    # Nur wer das letzte Rennen gefahren ist, wird übernommen
    drivers = client.get("/groups/get_drivers", headers=headers).get_json()["drivers"]
    assert sorted(d["number"] for d in drivers) == sorted(TOP10)
    assert over["guess"].points == 25  # alte Tipps bleiben erhalten


def test_late_judgment_of_old_season_keeps_new_standings(over, schedule):
    switch(over, schedule)
    over["guess"].judgments = {"bold_prediction": True}
    score_race(over["race"])
    assert over["guess"].points == 29
    assert over["group"].standings[0]["points"] == 0


def test_lineup_follows_new_numbers_teams_and_rookies(over, schedule):
    season = switch(over, schedule)
    race = season.next_race
    guess = Guess(user_id=over["member"].id, race_id=race.id, group_id=over["group"].id, season_id=season.id,
                  race_guess={"top10": TOP10, "pole": "1", "fastestLap": "4", "dod": None},
                  sprint_guess={"pole": "4", "overperformer": "1", "underperformer": "16", "picks": {"5": [1, "4"]}})
    db.session.add(guess)
    db.session.commit()
    old_result = dict(over["race"].result)

    # VER und NOR tauschen die Nummern, LEC wechselt das Team, ein Neuling kommt dazu
    field = [("VER", "Max Verstappen", "4", "Team"), ("NOR", "Lando Norris", "1", "Team"),
             ("LEC", "Charles Leclerc", "16", "Neues Team"), ("NEU", "Ein Neuling", "88", "Team")]
    seasons.sync_drivers(fp1(*field), season)

    entries = {e.driver.code: e for e in DriverNumber.query.filter_by(season_id=season.id)}
    assert (entries["VER"].number, entries["NOR"].number, entries["NEU"].number) == ("4", "1", "88")
    assert entries["LEC"].team.name == "Neues Team"
    assert "SAI" in entries  # fehlt im Training, ist aber getippt
    assert guess.race_guess["top10"][:3] == ["4", "1", "16"]
    assert (guess.race_guess["pole"], guess.race_guess["fastestLap"]) == ("4", "1")
    assert guess.sprint_guess == {"pole": "1", "overperformer": "4", "underperformer": "16", "picks": {"5": [1, "1"]}}

    # 2026 bleibt unverändert
    old = {e.driver.code: e.number for e in DriverNumber.query.filter_by(season_id=over["race"].season)}
    assert (old["VER"], old["NOR"]) == ("1", "4")
    assert over["race"].result == old_result and over["guess"].race_guess["top10"][0] == "1"


def test_lineup_drops_drivers_who_left_and_survives_missing_data(over, schedule):
    season = switch(over, schedule)
    seasons.sync_drivers(fp1(), season)  # keine Daten: nichts löschen
    assert DriverNumber.query.filter_by(season_id=season.id).count() == 10
    # gleiche Person, andere Schreibweise: kein zweiter Fahrer
    seasons.sync_drivers(fp1(("ANT", "Andrea Kimi Antonelli", "12", "Team")), season)
    assert [e.driver.name for e in DriverNumber.query.filter_by(season_id=season.id)] == ["Kimi Antonelli"]
    assert Driver.query.count() == len(DRIVERS)


def test_lineup_is_fetched_only_around_the_first_practice(over, schedule, monkeypatch):
    season = switch(over, schedule)
    loaded = []
    monkeypatch.setattr(results, "load_session", lambda *args: loaded.append(args) or fp1())
    results.update_lineup()
    assert loaded == []
    season.next_race.deadline_quali = over["now"] + timedelta(days=1)
    db.session.commit()
    results.update_lineup()
    assert loaded == [(2027, 1, "FP1")]


def test_missing_names_are_never_stored_as_none(over, schedule):
    season = switch(over, schedule)
    regulars = [("VER", "Max Verstappen", "1", "Red Bull"), ("NOR", "Lando Norris", "4", "McLaren")]
    # Zwei Ersatzfahrer, deren Daten noch fehlen: nicht derselbe Fahrer, kein Team "None"
    seasons.sync_drivers(fp1(*regulars, ("HIR", "None None", "50", "None"), ("ABC", "None None", "51", "")), season)
    entries = {e.number: e for e in DriverNumber.query.filter_by(season_id=season.id)}
    assert (entries["50"].driver.name, entries["51"].driver.name) == ("HIR", "ABC")
    assert entries["50"].team is None
    assert Team.query.filter(Team.name.in_(["None", ""])).count() == 0

    # Sobald die Angaben da sind, werden sie ergänzt, und danach nicht mehr überschrieben
    seasons.sync_drivers(fp1(*regulars, ("HIR", "Ryo Hirakawa", "50", "Haas")), season)
    seasons.sync_drivers(fp1(*regulars, ("HIR", "None None", "50", "None")), season)
    entry = DriverNumber.query.filter_by(season_id=season.id, number="50").one()
    assert (entry.driver.name, entry.team.name) == ("Ryo Hirakawa", "Haas")
