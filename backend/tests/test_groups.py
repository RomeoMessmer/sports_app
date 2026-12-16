from app.database import db
from conftest import auth
from test_guesses import CODES, prediction


def group_data(client, data):
    response = client.get(f"/groups/get_group_data?group_id={data['group'].id}", headers=auth(data["member"]))
    assert response.status_code == 200
    return response.get_json()


def test_group_page_shows_codes_instead_of_start_numbers(client, data):
    client.post("/groups/post_guess", json=prediction(data), headers=auth(data["member"]))
    assert group_data(client, data)["nextRace"]["myBet"] == CODES

    race = data["race"]
    race.finished = True
    race.result = {"top10": ["4", "1", "99"], "pole": "16", "fastest_lap": None}  # 99 gibt es nicht
    db.session.commit()

    page = group_data(client, data)
    assert page["nextRace"] is None
    last = page["lastRaces"][0]
    assert (last["result"], last["pole"], last["fastestLap"]) == (["NOR", "VER", "99"], "LEC", "TBD")
    bet = last["bets"][0]
    assert (bet["picks"], bet["pole"], bet["fastestLap"], bet["pitStrategy"]) == (CODES, "NOR", "LEC", ["M", "H"])
