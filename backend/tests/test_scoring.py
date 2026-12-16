from app.scoring import score_race_guess, score_sprint_guess

ACTUAL = ["1", "4", "16", "81", "63", "44", "12", "14", "55", "23"]
RESULT = {
    "top10": ACTUAL,
    "pole": "4",
    "fastest_lap": "16",
    "pit_strategies": [["MEDIUM", "HARD"], ["SOFT", "MEDIUM", "HARD"]],
    "sprint_results": ["4", "1", "16", "81", "63", "44", "12", "14"],
    "sprint_pole": "1",
}


def race_guess(top10, **extra):
    return {"top10": top10, "pole": None, "fastestLap": None, "pitStrategy": [], **extra}


def test_perfect_top10_gets_jackpot_winner_and_exact_podium():
    assert score_race_guess(race_guess(ACTUAL), RESULT, {}) == 25 + 1000 + 18


def test_all_ten_drivers_in_wrong_order():
    guess = ACTUAL[:8] + [ACTUAL[9], ACTUAL[8]]  # nur P9 und P10 vertauscht
    assert score_race_guess(race_guess(guess), RESULT, {}) == 25 + 100 + 18


def test_podium_in_wrong_order():
    guess = [ACTUAL[1], ACTUAL[0], ACTUAL[2]] + ACTUAL[3:]
    # Sieger falsch, alle 10 richtig, Podium nur als Menge richtig
    assert score_race_guess(race_guess(guess), RESULT, {}) == 100 + 15


def test_eight_of_ten_drivers():
    guess = ACTUAL[:8] + ["10", "27"]
    assert score_race_guess(race_guess(guess), RESULT, {}) == 25 + 8 + 18


def test_pole_fastest_lap_and_strategy():
    guess = race_guess(["10"] * 10, pole="4", fastestLap="16", pitStrategy=["MEDIUM", "HARD"])
    assert score_race_guess(guess, RESULT, {}) == 12 + 10 + 2


def test_judgments_add_bonus_points():
    guess = race_guess(["10"] * 10)
    assert score_race_guess(guess, RESULT, {"bold_prediction": True, "dotd": True}) == 4 + 1


def test_no_result_means_no_points():
    assert score_race_guess(race_guess(ACTUAL), {}, {}) == 0


def test_sprint_chips_pole_and_performers():
    guess = {
        "pole": "1",
        "picks": {"5": [1, "4"], "4": [2, "1"], "3": [8, "1"], "2": [3, "63"], "1": [4, "81"]},
    }
    judgments = {"sprint_overperformer": True, "sprint_underperformer": False}
    # Pole 8 + Chips 5, 4 und 1 + Overperformer 7
    assert score_sprint_guess(guess, RESULT, judgments) == 8 + 5 + 4 + 1 + 7
