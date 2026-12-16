"""
Testdaten für das F1-Tippspiel.

Aufruf im Backend-Ordner (dort, wo auch `flask --app app.app ...` funktioniert):

    python -m app.seed

ACHTUNG: Löscht ALLE Daten in der Datenbank und legt sie neu an.
Das Schema (Tabellen, Migrationen) bleibt unverändert.

Logins nach dem Seeden (Passwort für alle: test1234):
    test  – Haupt-Account, in allen Gruppen
    anna, tom, lisa, max

Tipps werden PRO GRUPPE gespeichert: ein User hat für jedes Rennen in jeder
seiner Gruppen einen eigenen Tipp. Alle Daten haben dasselbe Format wie im
echten Betrieb (Fahrer als Startnummer, Reifen als Name), die Punkte berechnet
die echte Auswertung aus app/scoring.py.
"""

import json
import random
from datetime import datetime, timedelta, timezone

from werkzeug.security import generate_password_hash

import app.app as app_module

# funktioniert mit `app = Flask(...)` und mit einer App-Factory `create_app()`
app = getattr(app_module, "app", None) or app_module.create_app()
from app.model_creation import create_new_group
from app.scoring import RACE_POINTS, SPRINT_POINTS, rescore_season
from app.models import (
    db,
    Driver,
    DriverNumber,
    Group,
    Guess,
    Race,
    Season,
    Team,
    Track,
    User,
)

random.seed(42)  # gleiche Daten bei jedem Lauf

PASSWORD = "test1234"
NEXT_RACE_IS_SPRINT = True  # auf False setzen, um ein normales Wochenende zu testen

# --------------------------------------------------------------------------- #
# Stammdaten
# --------------------------------------------------------------------------- #

TEAMS = {
    "Red Bull": "#3671C6",
    "McLaren": "#FF8000",
    "Ferrari": "#E8002D",
    "Mercedes": "#27F4D2",
    "Aston Martin": "#229971",
    "Alpine": "#FF87BC",
    "Williams": "#64C4FF",
    "Racing Bulls": "#6692FF",
    "Haas": "#B6BABD",
    "Audi": "#F50537",
    "Cadillac": "#A8A9AD",
}

# Reihenfolge = grobe Stärke (beeinflusst die simulierten Ergebnisse)
DRIVERS = [
    ("NOR", "Lando Norris", "McLaren", 1),
    ("VER", "Max Verstappen", "Red Bull", 3),
    ("PIA", "Oscar Piastri", "McLaren", 81),
    ("RUS", "George Russell", "Mercedes", 63),
    ("LEC", "Charles Leclerc", "Ferrari", 16),
    ("HAM", "Lewis Hamilton", "Ferrari", 44),
    ("ANT", "Andrea Kimi Antonelli", "Mercedes", 12),
    ("ALO", "Fernando Alonso", "Aston Martin", 14),
    ("SAI", "Carlos Sainz", "Williams", 55),
    ("ALB", "Alexander Albon", "Williams", 23),
    ("HAD", "Isack Hadjar", "Red Bull", 6),
    ("GAS", "Pierre Gasly", "Alpine", 10),
    ("HUL", "Nico Hülkenberg", "Audi", 27),
    ("BEA", "Oliver Bearman", "Haas", 87),
    ("LAW", "Liam Lawson", "Racing Bulls", 30),
    ("OCO", "Esteban Ocon", "Haas", 31),
    ("STR", "Lance Stroll", "Aston Martin", 18),
    ("BOR", "Gabriel Bortoleto", "Audi", 5),
    ("LIN", "Arvid Lindblad", "Racing Bulls", 41),
    ("COL", "Franco Colapinto", "Alpine", 43),
    ("PER", "Sergio Pérez", "Cadillac", 11),
    ("BOT", "Valtteri Bottas", "Cadillac", 77),
]
# Fahrer werden wie im echten Betrieb über ihre Startnummer (als String) gespeichert
NUMBERS = [str(d[3]) for d in DRIVERS]
STRENGTH = {number: i for i, number in enumerate(NUMBERS)}

# (Name, Land, Stadt, Sprint?) – Runden 1–5 sind vorbei, 6 ist das nächste Rennen
TRACKS = [
    ("Bahrain Grand Prix", "Bahrain", "Sakhir", False),
    ("Chinese Grand Prix", "China", "Shanghai", True),
    ("Japanese Grand Prix", "Japan", "Suzuka", False),
    ("Miami Grand Prix", "USA", "Miami", True),
    ("Monaco Grand Prix", "Monaco", "Monte Carlo", False),
    ("São Paulo Grand Prix", "Brazil", "São Paulo", NEXT_RACE_IS_SPRINT),
    ("Las Vegas Grand Prix", "USA", "Las Vegas", False),
    ("Abu Dhabi Grand Prix", "UAE", "Abu Dhabi", False),
]
FINISHED_ROUNDS = 5

USERS = ["test", "anna", "tom", "lisa", "max"]

# (Name, Passwort oder None, Mitglieder)
GROUPS = [
    ("Büro-Tippspiel", "f1", ["test", "anna", "tom", "lisa", "max"]),
    ("Familie", None, ["test", "anna", "lisa"]),
    ("Nur ich", None, ["test"]),  # zum Testen der "Einladen"-Ansicht
]

# Wer in welcher Gruppe bei welchem abgeschlossenen Rennen NICHT getippt hat
# (für "kein Tipp" in der Tippeinsicht): (User, Gruppe, Runde)
SKIPPED = {
    ("max", "Büro-Tippspiel", 1),
    ("lisa", "Büro-Tippspiel", 3),
    ("tom", "Büro-Tippspiel", 5),
    ("anna", "Familie", 2),
    ("test", "Familie", 4),
}

# Tipps fürs nächste Rennen, pro Gruppe: User -> was schon getippt wurde
NEXT_RACE_GUESSES = {
    "Büro-Tippspiel": {
        "test": {"race": True, "sprint": True},   # komplett → Formular vorbefüllt
        "anna": {"race": True, "sprint": False},  # nur Rennen
        "lisa": {"race": False, "sprint": True},  # nur Sprint
        # tom und max: noch nicht getippt
    },
    "Familie": {
        "test": {"race": True, "sprint": False},  # gleicher User, anderer Stand
        "anna": {"race": True, "sprint": True},
        # lisa: noch nicht getippt
    },
    # "Nur ich": test hat hier noch nicht getippt → "Jetzt tippen"
}

STRATEGIES = [
    ["MEDIUM", "HARD"],
    ["SOFT", "HARD"],
    ["HARD", "MEDIUM"],
    ["SOFT", "MEDIUM", "HARD"],
    ["MEDIUM", "HARD", "MEDIUM"],
    ["SOFT", "MEDIUM", "SOFT", "HARD"],
]


# --------------------------------------------------------------------------- #
# Hilfsfunktionen
# --------------------------------------------------------------------------- #


def utc_naive(dt: datetime) -> datetime:
    """SQLite speichert Zeitzonen nicht – deshalb naive UTC-Zeiten ablegen."""
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def noisy_order(noise: float) -> list[str]:
    """Fahrerreihenfolge nach Stärke plus Zufall."""
    return sorted(NUMBERS, key=lambda n: STRENGTH[n] + random.gauss(0, noise))


def make_result(is_sprint: bool) -> dict:
    """Gleiches Format wie app.results.fetch_result()."""
    order = noisy_order(4)
    points = {n: 0.0 for n in NUMBERS}
    for position, driver in enumerate(order[: len(RACE_POINTS)]):
        points[driver] += RACE_POINTS[position]
    result = {
        "top10": order[:10],
        "results": order,
        "pole": noisy_order(3)[0],
        "fastest_lap": random.choice(order[:8]),
        # Strategien, die tatsächlich gefahren wurden
        "pit_strategies": sorted({tuple(random.choice(STRATEGIES)) for _ in range(4)}),
        "points": points,
    }
    result["pit_strategies"] = [list(s) for s in result["pit_strategies"]]
    if is_sprint:
        sprint_order = noisy_order(4)
        result["sprint_results"] = sprint_order
        result["sprint_pole"] = noisy_order(3)[0]
        for position, driver in enumerate(sprint_order[: len(SPRINT_POINTS)]):
            points[driver] += SPRINT_POINTS[position]
    return result


def make_race_guess() -> dict:
    order = noisy_order(6)
    return {
        "top10": order[:10],
        "pole": noisy_order(4)[0],
        "fastestLap": random.choice(order[:6]),
        "pitStrategy": random.choice(STRATEGIES),
    }


def make_sprint_guess() -> dict:
    order = noisy_order(6)
    positions = random.sample(range(1, 11), 5)
    over, under = random.sample(NUMBERS, 2)
    return {
        "pole": noisy_order(4)[0],
        "overperformer": over,
        "underperformer": under,
        # gleiches Format wie validate_sprint_guess: {"5": [position, fahrer], ...}
        "picks": {
            str(weight): [pos, order[pos - 1]]
            for weight, pos in zip([5, 4, 3, 2, 1], positions)
        },
    }


def clear_db():
    for table in reversed(db.metadata.sorted_tables):
        db.session.execute(table.delete())
    db.session.commit()


# --------------------------------------------------------------------------- #
# Seed
# --------------------------------------------------------------------------- #


def seed():
    clear_db()
    now = datetime.now(timezone.utc)
    today_14 = now.replace(hour=14, minute=0, second=0, microsecond=0)

    # Teams
    teams = {name: Team(name=name, team_color=color.removeprefix("#")) for name, color in TEAMS.items()}
    db.session.add_all(teams.values())

    # Saison
    season = Season(
        year=now.year,
        number_of_races=len(TRACKS),
        number_of_sprints=sum(1 for t in TRACKS if t[3]),
        finished=False,
        standings={},
    )
    db.session.add(season)
    db.session.flush()  # season.id wird gebraucht

    # Fahrer + Startnummern + Teams für diese Saison
    for code, name, team, number in DRIVERS:
        driver = Driver(name=name, code=code, headshot_url=None)
        db.session.add(driver)
        db.session.add(
            DriverNumber(driver=driver, season=season, number=str(number), team=teams[team])
        )

    # Strecken + Rennen
    races = []
    for round_nr, (name, country, city, is_sprint) in enumerate(TRACKS, start=1):
        track = Track(name=name, country=country, city=city)
        db.session.add(track)
        db.session.flush()

        if round_nr <= FINISHED_ROUNDS:
            start = today_14 - timedelta(days=(FINISHED_ROUNDS + 1 - round_nr) * 7)
        else:
            start = today_14 + timedelta(days=3 + (round_nr - FINISHED_ROUNDS - 1) * 7)

        finished = round_nr <= FINISHED_ROUNDS
        result = make_result(is_sprint) if finished else None

        race = Race(
            season=season.id,
            round=round_nr,
            track=track.id,
            result=result if result else None,
            finished=finished,
            is_sprint=is_sprint,
            deadline_sprint_quali=utc_naive(start - timedelta(days=2, hours=-2)) if is_sprint else None,
            deadline_sprint=utc_naive(start - timedelta(days=1, hours=4)) if is_sprint else None,
            deadline_quali=utc_naive(start - timedelta(days=1)),
            deadline_race=utc_naive(start),
        )
        db.session.add(race)
        races.append((race, result))
    db.session.flush()

    # Nutzer
    users = {}
    for username in USERS:
        user = User(
            username=username,
            email=f"{username}@example.com",
            password=generate_password_hash(PASSWORD),
            championships=0,
        )
        db.session.add(user)
        users[username] = user

    # Gruppen
    groups = []
    for name, password, members in GROUPS:
        group = Group(
            name=name,
            password=generate_password_hash(password) if password else None,
            users=[users[m] for m in members],
        )
        db.session.add(group)
        groups.append(group)
    db.session.flush()

    # Echte WM-Tabelle aus den Ergebnissen der abgeschlossenen Rennen
    standings = {n: 0.0 for n in NUMBERS}
    for _, result in races[:FINISHED_ROUNDS]:
        for driver, points in result["points"].items():
            standings[driver] += points
    season.standings = standings

    # Tipps für abgeschlossene Rennen – für jede Gruppe eigene Tipps
    guess_count = 0
    for race, result in races[:FINISHED_ROUNDS]:
        for group in groups:
            for user in group.users:
                if (user.username, group.name, race.round) in SKIPPED:
                    continue
                db.session.add(
                    Guess(
                        user_id=user.id,
                        race_id=race.id,
                        group_id=group.id,
                        season_id=season.id,
                        completed=True,
                        race_guess=make_race_guess(),
                        sprint_guess=make_sprint_guess() if race.is_sprint else None,
                    )
                )
                guess_count += 1

    # Tipps für das nächste Rennen (noch ohne Punkte), ebenfalls pro Gruppe
    next_race, _ = races[FINISHED_ROUNDS]
    groups_by_name = {g.name: g for g in groups}
    for group_name, guesses in NEXT_RACE_GUESSES.items():
        group = groups_by_name[group_name]
        for username, parts in guesses.items():
            user = users[username]
            race_guess = make_race_guess() if parts["race"] else None
            sprint_guess = (
                make_sprint_guess() if parts["sprint"] and next_race.is_sprint else None
            )
            if not race_guess and not sprint_guess:
                continue
            db.session.add(
                Guess(
                    user_id=user.id,
                    race_id=next_race.id,
                    group_id=group.id,
                    season_id=season.id,
                    completed=bool(race_guess),
                    race_guess=race_guess,
                    sprint_guess=sprint_guess,
                    points=None,
                )
            )
            guess_count += 1

    db.session.commit()

    # Neue User landen bei der Registrierung in der globalen Gruppe
    global_group = create_new_group("Global Group")
    global_group.users.extend(users.values())
    db.session.commit()

    # Punkte, Gruppentabellen und Tipp-WM mit der echten Auswertung berechnen
    rescore_season(season.id)

    # Zusammenfassung
    print("Testdaten angelegt:")
    print(f"  Saison {season.year}: {len(DRIVERS)} Fahrer, {len(TEAMS)} Teams")
    print(f"  {FINISHED_ROUNDS} abgeschlossene Rennen, nächstes: Runde {next_race.round} "
          f"({TRACKS[next_race.round - 1][0]}, Sprint: {next_race.is_sprint})")
    print(f"  Gruppen: {', '.join(g.name for g in groups)}")
    print(f"  {guess_count} Tipps (pro User, Gruppe und Rennen)")
    print(f"  Logins: {', '.join(u + '@example.com' for u in USERS)} – Passwort: {PASSWORD}")
    print(f"  Gruppenpasswort 'Büro-Tippspiel': f1")


if __name__ == "__main__":
    with app.app_context():
        seed()
