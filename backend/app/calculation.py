import json

from app.database import db
from app.models import Guess, Race, Season, Group
from app.results import get_driver_standings_order

"""
This function calculates the points for all races that have finished
and adds the points to the guesser's standings for the group
The points are given by the following scheme:
    100 points - Top 10 completely correct (not in order)
    25 points - Winner correct
    18 points - Podium correct (in order)
    15 points - Podium correct (not in order)
    12 points - Polesitter correct
    10 points - Fastest Lap correct
    8 points - 8 / 10 drivers correct in Top 10
    6 points - 6 / 10 drivers correct in Top 10
    4 points - Bold Prediction for Qualifying correct
    2 points - Pit Strategy correct
    1 point - Driver of the Day correct
"""
def score_weekend(judgments=None):
    """
    judgments: optional dict keyed by str(guess.id), each value a dict of the
    subjective calls that can't be derived from race data, e.g.:
    {"sprint_overperformer": bool, "sprint_underperformer": bool,
     "bold_prediction": bool, "dotd": bool}
    Missing entries default to False (no points awarded for that call).
    """
    judgments = judgments or {}
    # Fetching all races that have not been calculated yet
    races_to_be_evaluated = Race.query.filter(Race.finished==True).all()
    for race in races_to_be_evaluated:
        # Fetching all guesses for the given race
        race_data = json.loads(race.result)
        actual_podium = race_data["top10"][:3]
        guesses = Guess.query.filter(Guess.race_id == race.id)
        for guess in guesses:
            group = Group.query.filter(Group.id == guess.group_id).first()
            guess_judgments = judgments.get(str(guess.id), {})
            points = 0
            guess_data = json.loads(guess.guess_data)
            group_user_standings = json.loads(group.user_standings)
            user_standings = json.loads(group_user_standings[str(guess.user_id)])
            try:
                sprint_pole = guess_data["sprint_pole"]
                sprint_guesses = guess_data["sprint_guesses"]
                if sprint_pole == race_data["sprint_pole"]:
                    points += 8
                if guess_judgments.get("sprint_overperformer", False):
                    points += 7
                if guess_judgments.get("sprint_underperformer", False):
                    points += 6
                guessed_positions = []
                for sprint_points in ["5", "4", "3", "2", "1"]:
                    guessed_position = int(sprint_guesses[sprint_points][0])
                    guessed_driver = sprint_guesses[sprint_points][1]
                    guessed_positions.append(guessed_position)
                    if guessed_driver == race_data["sprint_results"][guessed_position - 1]:
                        points += int(sprint_points)
                    if guessed_position <= 8:
                        user_standings[str(guessed_driver)] += 8 - guessed_position
                for position in [1, 2, 3, 4, 5, 6, 7, 8]:
                    driver = str(race_data["sprint_results"][position])
                    if position not in guessed_positions:
                        try:
                            user_standings[driver] += 8 - position
                        except KeyError:
                            user_standings[driver] = 8 - position
            except KeyError:
                pass
            guessed_podium = guess_data["top10"][:3]
            correct_guesses = 0
            race_points = [25, 18, 15, 12, 10, 8, 6, 4, 2 ,1]
            # Iterating through the guesses of a user and checking if the picked driver was somewhere in the Top 10
            for index, position_guess in enumerate(guess_data["top10"]):
                if index == 0 and actual_podium[0] == position_guess:
                    points += 25
                if position_guess in race_data["top10"]:
                    correct_guesses += 1
                try:
                    user_standings[str(position_guess)] += race_points[index]
                except KeyError:
                    user_standings[str(position_guess)] = race_points[index]
            if correct_guesses == 10:
                points += 100
            elif correct_guesses >= 8:
                points += 8
            elif correct_guesses >= 6:
                points += 6
            if actual_podium == guessed_podium:
                points += 18
            elif guessed_podium[0] in actual_podium:
                if guessed_podium[1] in actual_podium:
                    if (guessed_podium[2]) in actual_podium:
                        points += 15
            if guess_data["pole"] == race_data["pole"]:
                points += 12
            if guess_data["fastLap"] == race_data["fastest_lap"]:
                points += 10
            if guess_judgments.get("bold_prediction", False):
                points += 4
            if guess_data["pit_strategy"] in race_data["pit_strategies"]:
                points += 2
            if guess_judgments.get("dotd", False):
                points += 1
            standings = json.loads(group.standings)
            try:
                standings[str(guess.user_id)] += points
            except KeyError:
                standings[str(guess.user_id)] = points
            group.standings = json.dumps(standings)
            group_user_standings[str(guess.user_id)] = json.dumps(user_standings)
            group.user_standings = json.dumps(group_user_standings)
            db.session.commit()
    return "Success"


"""
This function checks if a guesser gets points for their predicted standings
If a driver is in the correct spot and their points are within 10% of the actual points
a guesser is rewarded 5 extra points
"""
def calculate_standings_points(season: Season):
    if season is None:
        return "No active season"
    groups_to_be_evaluated = Group.query.filter(Group.currentSeason == season.id).all()
    actual_standings = json.loads(season.standings)
    actual_standings_order = get_driver_standings_order(actual_standings)
    for group in groups_to_be_evaluated:
        groups_user_standings = json.loads(group.user_standings)
        group_standings = json.loads(group.standings)
        for user_id, user_standings_json in groups_user_standings.items():
            user_standings = json.loads(user_standings_json)
            user_standings_order = get_driver_standings_order(user_standings)
            for index, driver_no in enumerate(user_standings_order):
                if driver_no == actual_standings_order[index]:
                    if actual_standings[driver_no] * 1.1 >= user_standings[driver_no] >= actual_standings[driver_no] * 0.9:
                        group_standings[user_id] += 5
        group.standings = json.dumps(group_standings)
        db.session.commit()
    return "Success"





