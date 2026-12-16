from datetime import datetime

import pytest

from app.database import db
from app.models import Group, Guess, Race, Season
from app.scoring import score_race
from app.season_stats import best_stretch, lead_statistics
from conftest import auth

TOP10 = ["1", "4", "16", "81", "63", "44", "12", "14", "55", "23"]
RESULT = {"top10": TOP10, "pole": "4", "fastest_lap": "16", "pit_strategies": [["MEDIUM", "HARD"]], "dod": "16"}


@pytest.fixture
def season(data):
    """Drei beendete Rennen und ein offenes. Das Mitglied tippt Rennen 1 und 2, Rennen 3 nicht."""
    first = data["race"]
    races = [first] + [
        Race(season=first.season, round=n, track=first.track, finished=False, is_sprint=False,
             deadline_quali=datetime(2026, n, 1), deadline_race=datetime(2026, n, 2))
        for n in (2, 3, 4)
    ]
    db.session.add_all(races)
    db.session.flush()
    for race in races[:3]:
        race.finished, race.result = True, RESULT
    first.result = {**RESULT, "sprint_results": TOP10, "sprint_pole": "1"}

    def guess(race, race_guess, sprint_guess=None, judgments=None):
        db.session.add(Guess(user_id=data["member"].id, race_id=race.id, group_id=data["group"].id,
                             season_id=race.season, completed=True, race_guess=race_guess,
                             sprint_guess=sprint_guess, judgments=judgments or {}))

    guess(races[0],
          {"top10": TOP10, "pole": "4", "fastestLap": "1", "pitStrategy": ["MEDIUM", "HARD"], "dod": "16",
           "boldPrediction": "Alonso in Q3"},
          {"pole": "1", "overperformer": "10", "underperformer": "27",
           "picks": {"5": [1, "1"], "4": [2, "4"], "3": [3, "1"], "2": [4, "1"], "1": [5, "1"]}},
          {"bold_prediction": True, "sprint_overperformer": False})
    # 8 Fahrer richtig, Podium in falscher Reihenfolge, Bold Prediction noch nicht bewertet
    guess(races[1],
          {"top10": ["4", "1", "16"] + TOP10[3:8] + ["10", "27"], "pole": "1", "fastestLap": "16",
           "pitStrategy": ["SOFT", "HARD"], "dod": None, "boldPrediction": "Alonso in Q3"})
    db.session.commit()
    for race in races[:3]:
        score_race(race)
    return {**data, "races": races, "url": f"/groups/{data['group'].id}/statistics"}


def member_stats(client, season):
    response = client.get(season["url"], headers=auth(season["member"]))
    assert response.status_code == 200
    return response.get_json()


def test_only_members_see_statistics(client, season):
    assert client.get(season["url"]).status_code == 401
    assert client.get(season["url"], headers=auth(season["outsider"])).status_code == 403


def test_points_per_race_and_season_state(client, season):
    stats = member_stats(client, season)
    assert [race["round"] for race in stats["races"]] == [1, 2, 3]
    assert stats["finished"] is False
    member = stats["members"][0]
    # Rennen 1: 25+1000+18+12+2+1+4, Sprint 8+5+4. Rennen 2: 8+15+10. Rennen 3: nicht getippt
    assert member["points"] == [1079, 33, 0]
    assert member["guessed"] == 2
    assert sum(member["points"]) == season["group"].standings[0]["points"]

    season["races"][3].finished = True
    db.session.commit()
    assert member_stats(client, season)["finished"] is True


def test_categories_count_only_decided_guesses(client, season):
    categories = member_stats(client, season)["members"][0]["categories"]
    expected = {
        "winner": (1, 2), "top10_exact": (1, 2), "top10_all": (0, 2), "top10_8": (1, 2), "top10_6": (0, 2),
        "podium_exact": (1, 2), "podium_any": (1, 2), "pole": (1, 2), "fastest_lap": (1, 2),
        "pit_strategy": (1, 2),
        "dotd": (1, 1),  # beim zweiten Rennen nicht getippt
        "bold_prediction": (1, 1),  # die zweite ist noch nicht bewertet
        "sprint_pole": (1, 1), "sprint_chips": (2, 5), "sprint_overperformer": (0, 1),
    }
    assert {key: (c["hits"], c["total"]) for key, c in categories.items()} == expected


def test_statistics_without_finished_races(client, data):
    stats = client.get(f"/groups/{data['group'].id}/statistics", headers=auth(data["member"])).get_json()
    assert (stats["races"], stats["lead"], stats["finished"]) == ([], None, False)
    assert stats["members"][0]["bestRace"] is None


def test_best_stretch():
    points = [5, 0, 10, 20, 1, 30]
    assert best_stretch(points, 1) == {"from": 5, "to": 5, "points": 30}
    assert best_stretch(points, 3) == {"from": 3, "to": 5, "points": 51}
    assert best_stretch([7, 1, 7], 1)["from"] == 0  # Gleichstand: das frühere
    assert best_stretch([7, 1], 3) is None
    assert best_stretch([0, 0, 0], 3) is None


def test_lead_changes():
    # Stände: 10:5, 10:10 (Gleichstand, 1 bleibt vorn), 10:20, 40:20
    assert lead_statistics({1: [10, 0, 0, 30], 2: [5, 5, 10, 0]}) == {
        "changes": 2, "longestLeader": 1, "racesLed": 3,
    }
    assert lead_statistics({1: [0, 0], 2: [0, 0]}) is None
    assert lead_statistics({}) is None


def test_past_seasons_stay_available(client, season):
    old = db.session.get(Season, season["races"][0].season)
    season["races"][3].finished = True
    old.finished = True
    new = Season(year=2027, finished=False, standings={})
    newcomer = season["outsider"]
    season["group"].users.append(newcomer)
    db.session.add(new)
    db.session.flush()
    race = Race(season=new.id, round=1, track=season["races"][0].track, finished=False, is_sprint=False,
                deadline_quali=season["races"][0].deadline_quali, deadline_race=season["races"][0].deadline_race)
    db.session.add(race)
    db.session.commit()

    # Vor dem ersten Rennen 2027: 2026 wird gezeigt, ohne das neue Mitglied
    stats = member_stats(client, season)
    assert (stats["season"], stats["seasons"], stats["finished"]) == (2026, [2026], True)
    assert [m["username"] for m in stats["members"]] == ["member"]
    page = client.get(f"/groups/get_group_data?group_id={season['group'].id}", headers=auth(newcomer)).get_json()
    assert (page["season"], page["lastRaces"], page["hasStatistics"]) == (2027, [], True)

    race.finished, race.result = True, RESULT
    db.session.commit()
    stats = member_stats(client, season)
    assert (stats["season"], stats["seasons"], len(stats["members"])) == (2027, [2027, 2026], 2)

    headers = auth(season["member"])
    old_stats = client.get(season["url"] + "?season=2026", headers=headers).get_json()
    assert (old_stats["season"], old_stats["members"][0]["points"][:2]) == (2026, [1079, 33])
    assert client.get(season["url"] + "?season=2025", headers=headers).status_code == 404


def test_past_season_without_guesses_is_hidden(client, data):
    race = data["race"]
    race.finished, race.result = True, RESULT
    db.session.get(Season, race.season).finished = True
    db.session.add(Season(year=2027, finished=False, standings={}))
    db.session.commit()
    stats = client.get(f"/groups/{data['group'].id}/statistics", headers=auth(data["member"])).get_json()
    assert (stats["season"], stats["seasons"]) == (2027, [])


def test_championship_bonus_is_added_after_the_last_race(client, season):
    group, races = season["group"], season["races"]
    current = db.session.get(Season, races[0].season)
    other = Group(name="Ohne Tipp im letzten Rennen", users=[season["member"]])
    db.session.add(other)
    db.session.flush()
    db.session.add(Guess(user_id=season["member"].id, race_id=races[0].id, group_id=other.id, season_id=current.id,
                         completed=True, race_guess={"top10": TOP10}))
    # Getippte WM aus Rennen 1 und 2: NOR 43, VER 43, LEC 30, ... – echte WM: nur LEC passt ganz
    current.standings = {"1": 100, "4": 90, "16": 32}
    db.session.commit()
    comparison = f"/groups/{group.id}/season_comparison"
    headers = auth(season["member"])

    score_race(races[1])
    before = group.standings[0]
    assert before["championship_bonus"] is None
    assert member_stats(client, season)["members"][0]["championshipBonus"] is None
    assert client.get(comparison, headers=headers).get_json()["final"] is False

    races[3].finished, races[3].result = True, RESULT
    db.session.add(Guess(user_id=season["member"].id, race_id=races[3].id, group_id=group.id, season_id=current.id,
                         completed=True, race_guess=None))
    db.session.commit()
    for _ in range(2):  # mehrfaches Auswerten zählt den Bonus nicht doppelt
        score_race(races[3])
    after = group.standings[0]
    assert (after["points"], after["championship_bonus"]) == (before["points"] + 10, 10)
    assert other.standings[0]["championship_bonus"] is not None  # auch ohne Tipp im letzten Rennen
    assert client.get(comparison, headers=headers).get_json()["final"] is True

    # Die Statistik zeigt dieselbe Summe, auch noch nach dem Saisonwechsel
    current.finished = True
    db.session.add(Season(year=2027, finished=False, standings={}))
    db.session.commit()
    stats = client.get(season["url"] + "?season=2026", headers=headers).get_json()["members"][0]
    assert sum(stats["points"]) + stats["championshipBonus"] == after["points"]
