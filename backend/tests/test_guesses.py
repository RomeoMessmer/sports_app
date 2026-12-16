from datetime import datetime, timedelta, timezone

from app.database import db
from app.models import Guess
from conftest import auth

CODES = ["VER", "NOR", "LEC", "PIA", "RUS", "HAM", "ANT", "ALO", "SAI", "ALB"]
SPRINT = {
    "pole": "VER", "overperformer": "GAS", "underperformer": "HUL",
    "picks": [{"weight": w, "position": p, "driver": d}
              for w, p, d in [(5, 1, "VER"), (4, 2, "NOR"), (3, 3, "LEC"), (2, 4, "PIA"), (1, 5, "RUS")]],
}


def prediction(data, race=True, sprint=False):
    body = {"raceId": data["race"].id, "groupId": data["group"].id}
    if race:
        body["race"] = {"top10": CODES, "pole": "NOR", "fastestLap": "LEC", "pitStrategy": ["M", "H"]}
    if sprint:
        body["sprint"] = SPRINT
    return {"racePrediction": body}


def test_guess_is_stored_in_result_format(client, data):
    """Das Frontend schickt Kürzel, gespeichert werden Startnummern wie in den FastF1-Ergebnissen."""
    response = client.post("/groups/post_guess", json=prediction(data, sprint=True), headers=auth(data["member"]))
    assert response.status_code == 201

    guess = Guess.query.one()
    assert guess.race_guess["top10"][:3] == ["1", "4", "16"]
    assert guess.race_guess["pole"] == "4"
    assert guess.race_guess["pitStrategy"] == ["MEDIUM", "HARD"]
    assert guess.sprint_guess["picks"]["5"] == [1, "1"]
    assert guess.completed


def test_stored_guess_is_returned_with_codes(client, data):
    headers = auth(data["member"])
    client.post("/groups/post_guess", json=prediction(data, sprint=True), headers=headers)

    response = client.get(
        f"/groups/get_guess?race_id={data['race'].id}&group_id={data['group'].id}", headers=headers
    )
    guess = response.get_json()["guess"]
    assert guess["race"]["top10"] == CODES
    assert guess["race"]["pitStrategy"] == ["M", "H"]
    assert guess["sprint"]["picks"][0] == {"weight": 5, "position": 1, "driver": "VER"}


def test_bold_prediction_and_dotd_survive_saving(client, data):
    headers = auth(data["member"])
    body = prediction(data)
    body["racePrediction"]["race"] |= {"dod": "LEC", "boldPrediction": "  Alonso in Q3 "}
    assert client.post("/groups/post_guess", json=body, headers=headers).status_code == 201
    assert Guess.query.one().race_guess["dod"] == "16"

    url = f"/groups/get_guess?race_id={data['race'].id}&group_id={data['group'].id}"
    race = client.get(url, headers=headers).get_json()["guess"]["race"]
    assert (race["dod"], race["boldPrediction"]) == ("LEC", "Alonso in Q3")


def test_invalid_bold_prediction_or_dotd_is_rejected(client, data):
    for extra in ({"dod": "XXX"}, {"boldPrediction": "x" * 201}, {"boldPrediction": 5}):
        body = prediction(data)
        body["racePrediction"]["race"] |= extra
        response = client.post("/groups/post_guess", json=body, headers=auth(data["member"]))
        assert response.status_code == 400


def test_only_members_can_guess(client, data):
    response = client.post("/groups/post_guess", json=prediction(data), headers=auth(data["outsider"]))
    assert response.status_code == 403


def test_race_guess_is_locked_after_qualifying(client, data):
    data["race"].deadline_quali = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
    db.session.commit()
    response = client.post("/groups/post_guess", json=prediction(data), headers=auth(data["member"]))
    assert response.status_code == 403


def test_sprint_guess_is_locked_after_sprint_qualifying(client, data):
    data["race"].deadline_sprint_quali = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
    db.session.commit()
    headers = auth(data["member"])
    assert client.post("/groups/post_guess", json=prediction(data, race=False, sprint=True), headers=headers).status_code == 403
    # Der Renn-Tipp ist bis zum Qualifying weiter möglich
    assert client.post("/groups/post_guess", json=prediction(data), headers=headers).status_code == 201


def test_invalid_guess_is_rejected(client, data):
    body = prediction(data)
    body["racePrediction"]["race"]["top10"] = CODES[:9] + ["VER"]  # Fahrer doppelt
    response = client.post("/groups/post_guess", json=body, headers=auth(data["member"]))
    assert response.status_code == 400
    assert Guess.query.count() == 0
