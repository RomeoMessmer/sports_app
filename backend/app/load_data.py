"""
Importiert alte Tipps aus guesses_review.json ins Tippspiel.

Aufruf im Backend-Ordner:

    python -m app.load_data app/guesses_review.json --group "Tolle Gruppe"            # Probelauf
    python -m app.load_data app/guesses_review.json --group "Tolle Gruppe" --commit   # wirklich speichern

Ohne --commit wird nichts gespeichert, nur geprüft und berichtet.
Mehrfaches Ausführen ist unbedenklich: vorhandene Tipps (User + Rennen + Gruppe)
werden überschrieben, nicht doppelt angelegt.

Vorher müssen existieren:
  - die Saison (Standard 2026) mit ihren Rennen (Race.round)
  - die Startnummern der Saison in DriverNumber (zur Prüfung, ob es die Fahrer gibt)

Fahrer werden als Startnummer gespeichert (z. B. "63"), Reifen als Name (z. B. "MEDIUM")
– genau wie in der Datei. Fehlende User aus USER_MAP und die Gruppe werden angelegt.
"""
import argparse
import json
import re
import secrets
import sys

from werkzeug.security import generate_password_hash

import app.app as app_module
from app.scoring import rescore_season
from app.model_creation import create_new_group
from app.models import db, DriverNumber, Group, Guess, Race, Season, User

app = getattr(app_module, "app", None) or app_module.create_app()

# Name in der Datei -> username in der Datenbank. Bei Bedarf anpassen.
USER_MAP = {
    "Leti": "Leti",
    "Romeo": "Romeo",
}

COMPOUNDS = {"SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"}

# Feldnamen aus "zu spät, ignoriert: ..." -> Schlüssel in der Datei
LATE_FIELDS = {
    "pole": "pole",
    "sprint pole": "sprint_pole",
}


class Report:
    def __init__(self):
        self.lines = []
        self.errors = 0

    def warn(self, where, msg):
        self.lines.append(f"  ⚠  {where}: {msg}")

    def error(self, where, msg):
        self.errors += 1
        self.lines.append(f"  ✗  {where}: {msg}")

    def info(self, where, msg):
        self.lines.append(f"  ✓  {where}: {msg}")


def convert(entry, numbers, report):
    """Wandelt einen Eintrag der Datei ins Format der App um."""
    where = f"Runde {entry['round']:>2} {entry['user']}"
    g = entry["guess"]
    status = entry.get("status", "")

    if g is None:
        report.warn(where, "kein Tipp – übersprungen")
        return None, None

    if status.startswith("kein Tipp erkannt"):
        report.warn(where, "Status 'kein Tipp erkannt', aber Daten vorhanden – wird importiert, bitte prüfen")

    # "zu spät, ignoriert: pole" → Feld leeren
    late = re.search(r"zu spät, ignoriert: ([^;]+)", status)
    if late:
        for name in [n.strip() for n in late.group(1).split(",")]:
            key = LATE_FIELDS.get(name)
            if key and g.get(key) is not None:
                report.warn(where, f"{name} zu spät abgegeben – wird nicht importiert (Wert war {g[key]})")
                g[key] = None

    def code(number, field):
        """Startnummer unverändert übernehmen, nur prüfen, ob es sie in der Saison gibt."""
        if number is None:
            return None
        number = str(number)
        if number not in numbers:
            report.error(where, f"{field}: Startnummer {number} gibt es in dieser Saison nicht")
            return None
        return number

    top10 = [code(n, "Top 10") for n in g["top10"]]
    if len(top10) != 10 or None in top10 or len(set(top10)) != 10:
        report.error(where, f"Top 10 unvollständig oder doppelt: {g['top10']}")

    strategy = list(g.get("pit_strategy") or [])
    for c in strategy:
        if c not in COMPOUNDS:
            report.error(where, f"unbekannter Reifen: {c}")

    race_guess = {
        "top10": top10,
        "pole": code(g.get("pole"), "Pole"),
        "fastestLap": code(g.get("fastest_lap"), "Fastest Lap"),
        "pitStrategy": strategy,
        "dod": code(g.get("dod"), "Driver of the Day"),
        "boldPrediction": clean_text(g.get("bold_prediction")),
    }
    for field in ("pole", "fastestLap"):
        if race_guess[field] is None:
            report.warn(where, f"{field} fehlt")

    sprint_guess = None
    if g.get("sprint") or g.get("sprint_pole"):
        picks = {}
        for p in g.get("sprint") or []:
            weight = str(p["points"])
            if weight in picks:
                report.error(where, f"Sprint-Chip {weight} doppelt")
            picks[weight] = [p["position"], code(p["driver"], "Sprint-Tipp")]
        if sorted(picks) != ["1", "2", "3", "4", "5"]:
            report.error(where, f"Sprint-Chips unvollständig: {sorted(picks)}")

        sprint_guess = {
            "pole": code(g.get("sprint_pole"), "Sprint-Pole"),
            "overperformer": code(g.get("overperformer"), "Overperformer"),
            "underperformer": code(g.get("underperformer"), "Underperformer"),
            "picks": picks,
        }
        if sprint_guess["pole"] is None:
            report.warn(where, "Sprint-Pole fehlt")

    return race_guess, sprint_guess


def new_user(username, report):
    """Konto mit zufälligem Passwort: Login erst möglich, wenn eines gesetzt wurde."""
    report.warn(username, f"neues Konto – Passwort setzen mit: flask --app app.app set-password {username}")
    return User(username=username, password=generate_password_hash(secrets.token_urlsafe(32)),
                email=f"{username.lower()}@example.com")


def clean_text(text):
    if not text:
        return None
    return text.replace("<This message was edited>", "").strip() or None


def main():
    parser = argparse.ArgumentParser(description="Alte Tipps importieren")
    parser.add_argument("file", help="Pfad zur guesses_review.json")
    parser.add_argument("--group", required=True, help="Name der Gruppe, in die importiert wird")
    parser.add_argument("--season", type=int, default=2026)
    parser.add_argument("--commit", action="store_true", help="wirklich speichern (sonst nur Probelauf)")
    args = parser.parse_args()

    with open(args.file, encoding="utf-8") as f:
        entries = [e for e in json.load(f) if e["season"] == args.season]

    report = Report()

    with app.app_context():
        season = Season.query.filter_by(year=args.season).first()
        if season is None:
            sys.exit(f"Saison {args.season} existiert nicht.")

        group = Group.query.filter_by(name=args.group).first()
        user_1 = User.query.filter_by(username="Leti").first()
        user_2 = User.query.filter_by(username="Romeo").first()
        if user_1 is None:
            user_1 = new_user("Leti", report)
            db.session.add(user_1)
        if user_2 is None:
            user_2 = new_user("Romeo", report)
            db.session.add(user_2)
        if group is None:
            group = create_new_group(args.group)
        if user_1 not in group.users:
            group.users.append(user_1)
        if user_2 not in group.users:
            group.users.append(user_2)
        db.session.commit()

        numbers = {
            str(dn.number) for dn in DriverNumber.query.filter_by(season_id=season.id).all()
        }
        races = {r.round: r for r in Race.query.filter_by(season=season.id).all()}

        users = {}
        for name, username in USER_MAP.items():
            user = User.query.filter_by(username=username).first()
            if user is None:
                report.error(name, f"User '{username}' existiert nicht")
            elif user not in group.users:
                report.error(name, f"User '{username}' ist nicht Mitglied von '{group.name}'")
            else:
                users[name] = user

        imported = updated = 0
        for entry in sorted(entries, key=lambda e: (e["round"], e["user"])):
            where = f"Runde {entry['round']:>2} {entry['user']}"
            user = users.get(entry["user"])
            race = races.get(entry["round"])
            if user is None:
                report.error(where, "User unbekannt oder nicht in der Gruppe – übersprungen")
                continue
            if race is None:
                report.error(where, f"Rennen Runde {entry['round']} existiert nicht – übersprungen")
                continue

            errors_before = report.errors
            race_guess, sprint_guess = convert(entry, numbers, report)
            if race_guess is None and sprint_guess is None:
                continue
            if report.errors > errors_before:
                report.warn(where, "wegen Fehlern nicht importiert")
                continue

            if sprint_guess and not race.is_sprint:
                report.warn(where, "Sprint-Tipp vorhanden, aber Rennen ist kein Sprintwochenende")

            guess = Guess.query.filter_by(user_id=user.id, race_id=race.id, group_id=group.id).first()
            if guess is None:
                guess = Guess(user_id=user.id, race_id=race.id, group_id=group.id, season_id=season.id)
                db.session.add(guess)
                imported += 1
            else:
                updated += 1

            guess.race_guess = race_guess
            guess.sprint_guess = sprint_guess
            guess.completed = True
            guess.points = None  # wird von der Auswertung neu berechnet

        print(f"\nSaison {args.season} → Gruppe '{group.name}'")
        print("\n".join(report.lines) or "  keine Auffälligkeiten")
        print(f"\n{imported} neu, {updated} aktualisiert, {report.errors} Fehler")

        if args.commit:
            db.session.commit()
            print("Gespeichert.")
            print(f"{rescore_season(season.id)} Rennen neu ausgewertet.")
        else:
            db.session.rollback()
            print("Probelauf – nichts gespeichert. Mit --commit speichern.")


if __name__ == "__main__":
    main()