"""
Punkteauswertung für das Tippspiel.

Grundidee: Punkte werden pro Tipp in Guess.points gespeichert. Tabellen
(Group.standings) und Fahrer-Standings pro User (Group.user_standings) werden
danach immer komplett aus den Tipps NEU berechnet – nie aufaddiert.
Dadurch kann man alles beliebig oft auswerten, ohne doppelt zu zählen
(z. B. nach einem Import, einer Korrektur oder einer Regeländerung).

Benötigte Spalten:
    Group.standings       = db.Column(db.JSON, default=list)
    Group.user_standings  = db.Column(db.JSON, default=dict)
    Guess.judgments       = db.Column(db.JSON, default=dict)   # neu, siehe unten

Formate (Fahrer = Startnummer als String):
    race.result        {"top10": [...], "pole": "63", "fastest_lap": "12",
                        "pit_strategies": [["MEDIUM", "HARD"], ...],
                        "sprint_results": [...], "sprint_pole": "16", "dod": "16"}
    guess.race_guess   {"top10": [...], "pole", "fastestLap", "pitStrategy", "dod", "boldPrediction"}
    guess.sprint_guess {"pole", "overperformer", "underperformer", "picks": {"5": [pos, fahrer], ...}}
    guess.judgments    {"bold_prediction": true, "sprint_overperformer": true,
                        "sprint_underperformer": false, "dotd": true}
"""

from collections import defaultdict

from app.models import db, Group, Guess, Race, Season

RACE_POINTS = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1]  # Platz 1–10 im Rennen
SPRINT_POINTS = [8, 7, 6, 5, 4, 3, 2, 1]  # Platz 1–8 im Sprint

# Punkte im Tippspiel pro richtiger Kategorie
HIT_POINTS = {
    "winner": 25,
    "top10_exact": 1000, "top10_all": 100, "top10_8": 8, "top10_6": 6,
    "podium_exact": 18, "podium_any": 15,
    "pole": 12,
    "fastest_lap": 10,
    "pit_strategy": 2,
    "dotd": 1,
    "bold_prediction": 4,
    "sprint_pole": 8,
    "chip_1": 1, "chip_2": 2, "chip_3": 3, "chip_4": 4, "chip_5": 5,
    "sprint_overperformer": 7, "sprint_underperformer": 6,
}


# --------------------------------------------------------------------------- #
# Punkte für einen einzelnen Tipp (reine Funktionen, leicht zu testen)
# --------------------------------------------------------------------------- #


def race_hits(guess: dict, result: dict, judgments: dict) -> dict[str, bool]:
    """
    Welche Kategorien eines Renn-Tipps waren richtig? Grundlage für Punkte und Statistik.

    Enthalten sind nur Kategorien, die sich entscheiden lassen: Fehlt der Tipp, das
    Ergebnis oder die Bewertung durch den Admin, fehlt auch der Eintrag.
    """
    actual = result.get("top10") or []
    guessed = guess.get("top10") or []
    if not actual or len(guessed) != 10:
        return {}

    correct = len(set(guessed) & set(actual))  # Reihenfolge egal
    top10_exact = guessed == actual
    podium_exact = guessed[:3] == actual[:3]
    hits = {
        "winner": guessed[0] == actual[0],
        # Nur die beste Stufe zählt
        "top10_exact": top10_exact,
        "top10_all": correct == 10 and not top10_exact,
        "top10_8": 8 <= correct < 10,
        "top10_6": 6 <= correct < 8,
        "podium_exact": podium_exact,
        "podium_any": not podium_exact and set(guessed[:3]) == set(actual[:3]),
    }

    if guess.get("pole") and result.get("pole"):
        hits["pole"] = guess["pole"] == result["pole"]
    if guess.get("fastestLap") and result.get("fastest_lap"):
        hits["fastest_lap"] = guess["fastestLap"] == result["fastest_lap"]
    if guess.get("pitStrategy") and result.get("pit_strategies"):
        hits["pit_strategy"] = guess["pitStrategy"] in result["pit_strategies"]

    # Driver of the Day: wenn im Ergebnis eingetragen automatisch, sonst per Bewertung
    if result.get("dod"):
        if guess.get("dod"):
            hits["dotd"] = guess["dod"] == result["dod"]
    elif judgments.get("dotd") is not None:
        hits["dotd"] = judgments["dotd"]

    if judgments.get("bold_prediction") is not None:
        hits["bold_prediction"] = judgments["bold_prediction"]

    return hits


def sprint_hits(guess: dict, result: dict, judgments: dict) -> dict[str, bool]:
    """Wie race_hits, für den Sprint. Die Chips heißen "chip_1" bis "chip_5"."""
    sprint = result.get("sprint_results") or []
    if not sprint:
        return {}

    hits = {}
    if guess.get("pole") and result.get("sprint_pole"):
        hits["sprint_pole"] = guess["pole"] == result["sprint_pole"]

    for weight, (position, driver) in (guess.get("picks") or {}).items():
        hits[f"chip_{weight}"] = 1 <= position <= len(sprint) and sprint[position - 1] == driver

    for key in ("sprint_overperformer", "sprint_underperformer"):
        if judgments.get(key) is not None:
            hits[key] = judgments[key]

    return hits


def points_for(hits: dict[str, bool]) -> int:
    return sum(HIT_POINTS[category] for category, hit in hits.items() if hit)


def score_race_guess(guess: dict, result: dict, judgments: dict) -> int:
    return points_for(race_hits(guess, result, judgments))


def score_sprint_guess(guess: dict, result: dict, judgments: dict) -> int:
    return points_for(sprint_hits(guess, result, judgments))


def add_to_user_standings(standings: dict, guess: Guess, result: dict) -> None:
    """Vergibt die WM-Punkte eines Tipps an die Fahrer in den Standings des Users."""
    if guess.race_guess:
        for index, driver in enumerate(guess.race_guess.get("top10") or []):
            if driver and index < len(RACE_POINTS):
                standings[driver] += RACE_POINTS[index]

    sprint = result.get("sprint_results") or []
    if guess.sprint_guess and sprint:
        guessed_positions = set()
        for position, driver in (guess.sprint_guess.get("picks") or {}).values():
            guessed_positions.add(position)
            if position <= len(SPRINT_POINTS):
                standings[driver] += SPRINT_POINTS[position - 1]

        # Nicht getippte Plätze: der echte Fahrer bekommt seine Sprintpunkte
        for position in range(1, len(SPRINT_POINTS) + 1):
            if position not in guessed_positions and position <= len(sprint):
                standings[sprint[position - 1]] += SPRINT_POINTS[position - 1]


# --------------------------------------------------------------------------- #
# Auswertung in der Datenbank
# --------------------------------------------------------------------------- #


def score_race(race: Race) -> None:
    """Setzt Guess.points für alle Tipps eines Rennens und aktualisiert die Gruppen."""
    if not race.result:
        return

    group_ids = set()
    for guess in Guess.query.filter_by(race_id=race.id).all():
        judgments = guess.judgments or {}
        points = 0
        if guess.race_guess:
            points += score_race_guess(guess.race_guess, race.result, judgments)
        if guess.sprint_guess:
            points += score_sprint_guess(guess.sprint_guess, race.result, judgments)
        guess.points = points
        group_ids.add(guess.group_id)

    db.session.flush()
    # Die Gruppentabellen gehören der laufenden Saison. Wird ein altes Rennen nachträglich
    # bewertet, ändern sich nur die Punkte der Tipps
    if not db.session.get(Season, race.season).finished:
        for group_id in group_ids:
            update_group(db.session.get(Group, group_id), race.season)
    db.session.commit()


def update_group(group: Group, season_id: int) -> None:
    """Berechnet Tabelle und Fahrer-Standings einer Gruppe komplett neu."""
    rows = (
        db.session.query(Guess, Race)
        .join(Race, Race.id == Guess.race_id)
        .filter(
            Guess.group_id == group.id,
            Guess.season_id == season_id,
            Race.finished.is_(True),
        )
        .order_by(Race.round)
        .all()
    )

    totals = defaultdict(int)
    last_points = defaultdict(int)
    driver_standings = defaultdict(lambda: defaultdict(int))
    last_round = max((race.round for _, race in rows), default=None)

    for guess, race in rows:
        user_key = str(guess.user_id)
        totals[user_key] += guess.points or 0
        if race.round == last_round:
            last_points[user_key] = guess.points or 0
        add_to_user_standings(driver_standings[user_key], guess, race.result or {})

    group.standings = sorted(
        (
            {
                "user_id": user.id,
                "username": user.username,
                "points": totals[str(user.id)],
                "last_race_points": last_points[str(user.id)],
            }
            for user in group.users
        ),
        key=lambda s: s["points"],
        reverse=True,
    )
    group.user_standings = {
        str(user.id): dict(driver_standings[str(user.id)]) for user in group.users
    }


def rescore_season(season_id: int) -> int:
    """Alle beendeten Rennen einer Saison neu auswerten (z. B. nach einem Import)."""
    races = Race.query.filter_by(season=season_id, finished=True).order_by(Race.round).all()
    for race in races:
        score_race(race)
    return len(races)





