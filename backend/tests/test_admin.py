import pytest

from app.database import db
from app.models import Group, Guess
from conftest import auth

# Kein Tipp trifft automatisch, damit nur die Bewertungen Punkte bringen
RACE_GUESS = {
    "top10": ["10", "27", "23", "55", "14", "12", "44", "63", "81", "16"],
    "pole": None, "fastestLap": None, "pitStrategy": [],
}
RESULT = {"top10": ["1"] * 10, "sprint_results": ["1", "4"], "points": {}}


@pytest.fixture
def judged(data):
    """Beendetes Sprintrennen mit zwei Tipps, beide mit Gasly als Overperformer. outsider ist Admin."""
    race, member, admin = data["race"], data["member"], data["outsider"]
    admin.is_admin = True
    race.finished = True
    race.result = RESULT
    other = Group(name="zweite", users=[member])
    db.session.add(other)
    db.session.flush()
    guesses = []
    for group, dod, under in ((data["group"], "16", "27"), (other, "4", "23")):
        guesses.append(Guess(
            user_id=member.id, race_id=race.id, group_id=group.id, season_id=race.season, completed=True,
            race_guess={**RACE_GUESS, "dod": dod, "boldPrediction": "Alonso in Q3"},
            sprint_guess={"pole": None, "overperformer": "10", "underperformer": under, "picks": {}},
        ))
    db.session.add_all(guesses)
    db.session.commit()
    return {**data, "admin": admin, "guesses": guesses, "url": f"/admin/races/{race.id}"}


def put(client, judged, body):
    return client.put(judged["url"] + "/judgments", json=body, headers=auth(judged["admin"]))


def points(judged):
    return [g.points for g in judged["guesses"]]


def test_only_admins_have_access(client, judged):
    urls = [("get", "/admin/races"), ("get", judged["url"]), ("put", judged["url"] + "/judgments")]
    for method, url in urls:
        assert getattr(client, method)(url).status_code == 401
        assert getattr(client, method)(url, headers=auth(judged["member"])).status_code == 403


def test_revoked_admin_loses_access_with_existing_token(client, judged):
    headers = auth(judged["admin"])
    assert client.get("/admin/races", headers=headers).status_code == 200
    judged["admin"].is_admin = False
    db.session.commit()
    assert client.get("/admin/races", headers=headers).status_code == 403


def test_me_tells_the_frontend_who_is_admin(client, judged):
    me = client.get("/auth/me", headers=auth(judged["admin"])).get_json()
    assert (me["username"], me["isAdmin"]) == ("outsider", True)
    assert client.get("/auth/me", headers=auth(judged["member"])).get_json()["isAdmin"] is False


def test_bold_verdict_counts_for_one_guess_and_updates_standings(client, judged):
    first = judged["guesses"][0]
    assert put(client, judged, {"bold": {str(first.id): True}}).status_code == 200
    assert points(judged) == [4, 0]
    assert judged["group"].standings[0]["points"] == 4


def test_performer_verdict_counts_for_everyone_who_picked_the_driver(client, judged):
    put(client, judged, {"overperformer": {"GAS": True}, "underperformer": {"HUL": True}})
    assert points(judged) == [7 + 6, 7]


def test_dotd_is_scored_for_all_guesses_and_can_be_corrected(client, judged):
    assert put(client, judged, {"dotd": "LEC"}).get_json()["dotd"] == "LEC"
    assert points(judged) == [1, 0]
    put(client, judged, {"dotd": "NOR"})
    assert points(judged) == [0, 1]
    put(client, judged, {"dotd": None})
    assert points(judged) == [0, 0]
    assert judged["race"].result == RESULT


def test_omitted_fields_stay_and_null_reopens(client, judged):
    key = str(judged["guesses"][0].id)
    put(client, judged, {"dotd": "LEC", "bold": {key: True}})
    put(client, judged, {"overperformer": {"GAS": False}})
    assert points(judged) == [1 + 4, 0]
    put(client, judged, {"bold": {key: None}})
    assert points(judged) == [1, 0]
    assert "bold_prediction" not in judged["guesses"][0].judgments


def test_open_count(client, judged):
    def open_count():
        return client.get("/admin/races", headers=auth(judged["admin"])).get_json()["races"][0]["open"]

    # 2 Bold Predictions, 1 Overperformer, 2 Underperformer, Driver of the Day
    assert open_count() == 6
    put(client, judged, {"dotd": "VER", "overperformer": {"GAS": False}, "underperformer": {"HUL": True, "ALB": False},
                         "bold": {str(g.id): False for g in judged["guesses"]}})
    assert open_count() == 0


@pytest.mark.parametrize("body", [
    {"dotd": "XXX"}, {"dotd": ["LEC"]}, {"bold": {"999": True}}, {"bold": [1]},
    {"overperformer": {"VER": True}}, {"overperformer": {"GAS": "yes"}}, [],
])
def test_invalid_judgments_change_nothing(client, judged, body):
    assert put(client, judged, body).status_code == 400
    assert all(not g.judgments for g in judged["guesses"])


def test_unfinished_race_cannot_be_judged(client, judged):
    judged["race"].finished = False
    db.session.commit()
    assert client.get(judged["url"], headers=auth(judged["admin"])).status_code == 400
    assert put(client, judged, {"dotd": "LEC"}).status_code == 400
