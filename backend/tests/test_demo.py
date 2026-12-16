import pytest

from app import results
from app.config import DEMO_DB_PATH, settings_for
from app.database import db
from app.demo import reset_demo
from app.models import Group, Guess, Race, User
from app.seed import DRIVERS
from conftest import auth

CODES = [driver[0] for driver in DRIVERS]


@pytest.fixture
def demo(app, monkeypatch):
    monkeypatch.setitem(app.config, "DEMO", True)
    monkeypatch.setattr(results, "check_for_results", lambda: pytest.fail("Die Demo ruft keine Ergebnisse ab"))
    results.init_app()


def login(client):
    data = client.post("/auth/demo").get_json()
    return data["user"], {"Authorization": f"Bearer {data['token']}"}


def test_demo_uses_its_own_database_and_login_key(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///echte.db")
    real, demo = settings_for(False), settings_for(True)
    assert real["database"] == "sqlite:///echte.db"
    assert demo["database"] == f"sqlite:///{DEMO_DB_PATH}"
    assert real["jwt_key"] != demo["jwt_key"]


def test_normal_app_has_no_demo(client, data):
    assert client.post("/auth/demo").status_code == 404
    assert client.get("/home/").get_json()["demo"] is False
    with pytest.raises(RuntimeError):
        reset_demo()
    assert User.query.count() == 2


def test_visitor_sees_a_full_season(client, demo):
    assert client.get("/home/").get_json()["demo"] is True
    user, headers = login(client)
    assert (user["username"], user["isAdmin"]) == ("Paul", False)
    group = Group.query.filter_by(name="Büro-Tippspiel").one()
    page = client.get(f"/groups/get_group_data?group_id={group.id}", headers=headers).get_json()
    assert len(page["standings"]) == 5 and page["standings"][0]["points"] > 0
    assert page["nextRace"]["locked"] is False
    assert client.get(f"/groups/{group.id}/statistics", headers=headers).status_code == 200
    assert client.get("/groups/ranking", headers=headers).get_json()["entries"]


def test_visitors_can_only_tip(client, demo):
    _, headers = login(client)
    blocked = [
        ("/auth/login", {"email": "test@example.com", "password": "test1234"}),
        ("/auth/register", {}), ("/auth/change_password", {}),
        ("/groups/new_group", {"name": "x"}), ("/groups/join_group", {"groupId": 1}),
    ]
    for url, body in blocked:
        response = client.post(url, json=body, headers=headers)
        assert (response.status_code, response.get_json()["message"]) == (403, "Das ist in der Demo nicht möglich")
    assert client.put("/admin/races/1/judgments", json={}, headers=headers).status_code == 403
    assert client.post("/auth/logout").status_code == 200


def test_tips_are_saved_without_free_text_and_reset(client, demo):
    user, headers = login(client)
    race = Race.query.filter_by(finished=False).order_by(Race.round).first()
    group = Group.query.filter_by(name="Büro-Tippspiel").one()
    mine = dict(user_id=user["id"], race_id=race.id, group_id=group.id)
    before = Guess.query.filter_by(**mine).one().race_guess

    tip = {"top10": CODES[-10:], "pole": "BOT", "fastestLap": "PER", "pitStrategy": ["S", "H"],
           "boldPrediction": "Text eines Besuchers"}
    body = {"racePrediction": {"raceId": race.id, "groupId": group.id, "race": tip}}
    assert client.post("/groups/post_guess", json=body, headers=headers).status_code == 201
    saved = Guess.query.filter_by(**mine).one().race_guess
    assert saved["pole"] == "77"
    assert saved["boldPrediction"] == before["boldPrediction"]

    # Stündlicher Lauf: alles zurück auf Anfang, Besucher bleiben angemeldet
    assert results.run_updates() == ["Demo zurückgesetzt"]
    db.session.expire_all()
    assert Guess.query.filter_by(**mine).one().race_guess == before
    assert client.get("/auth/me", headers=headers).get_json()["username"] == "Paul"
