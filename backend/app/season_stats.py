"""
Saisonstatistik einer Gruppe: Punkteverlauf, Bestleistungen und Trefferquoten.

Die Trefferquoten kommen aus denselben Funktionen wie die Punkte (app/scoring.py),
damit Statistik und Tabelle immer zusammenpassen.
"""
from itertools import accumulate

from app.database import db
from app.models import Group, Guess, Race, Season
from app.scoring import championship_bonus, race_hits, sprint_hits

STRETCH = 3  # Länge der besten Serie in Rennen


def seasons_with_statistics(group: Group) -> list[Season]:
    """Saisons mit Ergebnissen, die neueste zuerst. Alte nur, wenn die Gruppe damals getippt hat."""
    raced = {season_id for (season_id,) in db.session.query(Race.season).filter(Race.finished.is_(True)).distinct()}
    guessed = {season_id for (season_id,) in db.session.query(Guess.season_id).filter_by(group_id=group.id).distinct()}
    return [
        season for season in Season.query.order_by(Season.year.desc())
        if season.id in raced and (not season.finished or season.id in guessed)
    ]


def group_statistics(group: Group, season: Season) -> dict:
    all_races = Race.query.filter_by(season=season.id).order_by(Race.round).all()
    races = [race for race in all_races if race.finished]
    users = sorted(group.users, key=lambda user: user.id)

    guesses = {
        (guess.user_id, guess.race_id): guess
        for guess in Guess.query.filter_by(group_id=group.id, season_id=season.id)
        if guess.race_guess or guess.sprint_guess
    }
    if season.finished:  # wer erst später beigetreten ist, gehört nicht in eine alte Saison
        took_part = {user_id for user_id, _ in guesses}
        users = [user for user in users if user.id in took_part]
    bonus = championship_bonus(group, season)
    members = [
        {"id": user.id, "username": user.username,
         "championshipBonus": bonus[user.id] if bonus else None,
         **member_statistics(races, [guesses.get((user.id, race.id)) for race in races])}
        for user in users
    ]
    return {
        "season": season.year,
        "seasons": [s.year for s in seasons_with_statistics(group)],
        "finished": bool(races) and len(races) == len(all_races),
        "races": [{"round": race.round, "name": race.get_race_name} for race in races],
        "members": members,
        "lead": lead_statistics({m["id"]: m["points"] for m in members}),
    }


def member_statistics(races: list[Race], guesses: list[Guess | None]) -> dict:
    """guesses[i] gehört zu races[i], None = nicht getippt."""
    points = [(guess.points or 0) if guess else 0 for guess in guesses]
    return {
        "points": points,  # pro Rennen
        "guessed": sum(1 for guess in guesses if guess),
        "bestRace": best_stretch(points, 1),
        "bestStretch": best_stretch(points, STRETCH),
        "categories": category_statistics(races, guesses),
    }


def best_stretch(points: list[int], length: int) -> dict | None:
    """Beste Serie aufeinanderfolgender Rennen. Bei Gleichstand die frühere, None ohne Punkte."""
    sums = [sum(points[i:i + length]) for i in range(len(points) - length + 1)]
    if not sums or max(sums) <= 0:
        return None
    start = sums.index(max(sums))
    return {"from": start, "to": start + length - 1, "points": sums[start]}  # Indizes in races


def category_statistics(races: list[Race], guesses: list[Guess | None]) -> dict[str, dict]:
    """Kategorie -> {"hits": richtige Tipps, "total": alle entschiedenen Tipps}"""
    stats: dict[str, dict] = {}
    for race, guess in zip(races, guesses):
        if guess is None:
            continue
        args = race.result or {}, guess.judgments or {}
        hits = {**race_hits(guess.race_guess or {}, *args), **sprint_hits(guess.sprint_guess or {}, *args)}
        for category, hit in hits.items():
            key = "sprint_chips" if category.startswith("chip_") else category
            entry = stats.setdefault(key, {"hits": 0, "total": 0})
            entry["hits"] += bool(hit)
            entry["total"] += 1
    return stats


def lead_statistics(points: dict[int, list[int]]) -> dict | None:
    """Wie oft wechselte die Führung, und wer lag am längsten vorn? None ohne Punkte."""
    totals = {user_id: list(accumulate(values)) for user_id, values in points.items()}
    leader, changes, races_led = None, 0, {}
    for i in range(max((len(values) for values in totals.values()), default=0)):
        best = max(values[i] for values in totals.values())
        if best <= 0:
            continue
        # Bei Gleichstand bleibt vorn, wer schon vorn war
        if leader is None or totals[leader][i] < best:
            new_leader = next(user_id for user_id, values in totals.items() if values[i] == best)
            changes += leader is not None
            leader = new_leader
        races_led[leader] = races_led.get(leader, 0) + 1
    if leader is None:
        return None
    longest = max(races_led, key=races_led.get)
    return {"changes": changes, "longestLeader": longest, "racesLed": races_led[longest]}
