"""
Import alter Tipps aus einem WhatsApp-Chatexport.

Ablauf:
  1. parse_export()      Textdatei -> Liste von Nachrichten (Zeit, Absender, Text)
  2. load_deadlines()    Rennkalender -> Tippschluss pro Rennen
  3. assign_to_races()   Nachrichten den Rennen zuordnen
  4. parse_guess()       Nachrichtentext -> strukturierter Tipp  (an euer Format anpassen!)
  5. write_review()      Ergebnis als JSON zum Prüfen speichern
  6. import_reviewed()   geprüfte JSON-Datei in die Datenbank schreiben

Aufruf:
  python whatsapp_import.py chat.txt          -> erzeugt guesses_review.json
  (Datei prüfen, unklare Fälle korrigieren)
  python whatsapp_import.py --import           -> schreibt in die DB
"""
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

import fastf1

# --------------------------------------------------------------------------
# Konfiguration
# --------------------------------------------------------------------------
SEASONS = [2025, 2026]
LOCAL_TZ = ZoneInfo("Europe/Berlin")      # Zeitzone der Handys im Export
REVIEW_FILE = "guesses_review.json"
GROUP_ID = 1                              # Gruppe, in die importiert wird

# Tippschluss: Beginn dieser Session ‚(erste gefundene zählt)
DEADLINE_SESSIONS = ["Sprint Qualifying", "Sprint", "Qualifying", "Race"]

# "1. Charles 4" -> Punkte 1, Fahrer Charles, getippte Platzierung 4
SPRINT_LINE = re.compile(r"^\s*(\d)\s*[.)]\s*(.+?)\s+(\d{1,2})\s*$")
SPRINT_TIP_SIZE = 5

# WhatsApp-Anzeigename -> Benutzername in der App
# WhatsApp-Anzeigename -> Benutzername in der App
SENDER_TO_USER = {
    "Pum Pum": "Leti",
    "Romeo": "Romeo"
    # ...
}

# Schreibweisen im Chat -> Startnummer
DRIVER_ALIASES = {
    "ver": "1", "verstappen": "1", "max": "1", "max verstappen": "1",
    "lec": "16", "leclerc": "16", "charles": "16", "charles leclerc": "16",
    "nor": "4", "norris": "4", "lando": "4", "lando norris": "4",
    "hamilton": "44", "lewis": "44", "lewis hamilton": "44",
    "piastri": "81", "oscar": "81", "oscar piastri": "81",
    "sainz": "55", "carlos": "55", "carlos sainz": "55",
    "russell": "63", "george": "63", "george russell": "63",
    "perez": "11", "sergio": "11", "checo": "11", "sergio perez": "11",
    "alonso": "14", "fernando": "14", "fernando alonso": "14",
    "gasly": "10", "pierre": "10", "pierre gasly": "10",
    "hülkenberg": "27", "nico": "27", "nico hülkenberg": "27",
    "tsunoda": "22", "yuki": "22", "yuki tsunoda": "22",
    "stroll": "18", "lance": "18", "lance stroll": "18",
    "ocon": "31", "esteban": "31", "esteban ocon": "31",
    "magnussen": "20", "kevin": "20", "kevin magnussen": "20",
    "albon": "23", "alex": "23", "alex albon": "23", "alexander albon": "23",
    "ricciardo": "3", "daniel": "3", "daniel ricciardo": "3",
    "bearman": "87", "ollie": "87", "ollie bearman": "87", "oliver bearman": "87",
    "colapinto": "43", "franco": "43", "franco colapinto": "43",
    "zhou": "24", "guanyu": "24", "zhou guanyu": "24",
    "lawson": "30", "liam": "30", "liam lawson": "30",
    "bottas": "77", "valtteri": "77", "valtteri bottas": "77",
    "sargeant": "2", "logan": "2", "logan sargeant": "2",
    "doohan": "7", "jack": "7", "jack doohan": "7",
    "antonelli": "12", "kimi": "12", "kimi antonelli": "12",
    "hadjar": "6", "isack": "6", "isack hadjar": "6",
    "bortoleto": "5", "gabriel": "5", "gabriel bortoleto": "5",
    "lindblad": "41", "arvid": "41", "arvid lindblad": "41",
    # ...
}

# Kürzel der Pit-Strategie -> Reifenbezeichnung wie in fastf1
COMPOUNDS = {"S": "SOFT", "M": "MEDIUM", "H": "HARD", "I": "INTERMEDIATE", "W": "WET"}

# --------------------------------------------------------------------------
# 1. Export einlesen
# --------------------------------------------------------------------------
# iOS:     [16.03.24, 14:32:10] Name: Text
# Android: 16.03.24, 14:32 - Name: Text
MESSAGE_PATTERNS = [
    re.compile(r"^\[(\d{1,2}\.\d{1,2}\.\d{2,4}), (\d{1,2}:\d{2}(?::\d{2})?)\] ([^:]+): (.*)$"),
    re.compile(r"^(\d{1,2}\.\d{1,2}\.\d{2,4}), (\d{1,2}:\d{2}) - ([^:]+): (.*)$"),
]


@dataclass
class Message:
    time: datetime   # UTC
    sender: str
    text: str


def _clean(line: str) -> str:
    # WhatsApp fügt unsichtbare Steuerzeichen und Sonder-Leerzeichen ein
    for invisible in ("\u200e", "\u200f", "\u2060", "\ufeff"):
        line = line.replace(invisible, "")
    return line.replace("\u202f", " ").replace("\xa0", " ").rstrip("\n")


def _parse_time(date_str: str, time_str: str) -> datetime:
    for date_fmt in ("%d.%m.%y", "%d.%m.%Y"):
        for time_fmt in ("%H:%M:%S", "%H:%M"):
            try:
                local = datetime.strptime(f"{date_str} {time_str}", f"{date_fmt} {time_fmt}")
                return local.replace(tzinfo=LOCAL_TZ).astimezone(ZoneInfo("UTC"))
            except ValueError:
                pass
    raise ValueError(f"Unbekanntes Datumsformat: {date_str} {time_str}")


def parse_export(path: str) -> list[Message]:
    messages: list[Message] = []
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = _clean(raw)
            for pattern in MESSAGE_PATTERNS:
                match = pattern.match(line)
                if match:
                    date_str, time_str, sender, text = match.groups()
                    messages.append(Message(_parse_time(date_str, time_str), sender.strip(), text))
                    break
            else:
                # Keine neue Nachricht -> Fortsetzung der vorherigen (mehrzeilig)
                if messages and line:
                    messages[-1].text += "\n" + line
    return messages


# --------------------------------------------------------------------------
# 2. Tippschluss pro Rennen bestimmen
# --------------------------------------------------------------------------
@dataclass
class RaceDeadline:
    season: int
    round: int
    name: str
    deadline: datetime
    session: str# UTC


def load_deadlines(seasons: list[int]) -> list[RaceDeadline]:
    deadlines = []
    for season in seasons:
        schedule = fastf1.get_event_schedule(season, include_testing=False)
        for _, event in schedule.iterrows():
            sessions = {event[f"Session{i}"]: event[f"Session{i}DateUtc"] for i in range(1, 6)}
            for name in DEADLINE_SESSIONS:
                if name in sessions:
                    utc = sessions[name].to_pydatetime().replace(tzinfo=ZoneInfo("UTC"))
                    deadlines.append(RaceDeadline(season, int(event["RoundNumber"]),
                                                  event["EventName"], utc, name))
    return sorted(deadlines, key=lambda d: d.deadline)

def parse_sprint_guess(messages: list[Message]) -> tuple[list | None, list[str]]:
    """Neueste Nachricht mit 5 Sprint-Zeilen gilt. Liefert (Picks, Probleme)."""
    for msg in reversed(messages):
        picks, unknown = [], []
        for line in msg.text.splitlines():
            if m := SPRINT_LINE.match(line):
                driver = _driver(m.group(2))
                if driver is None:
                    unknown.append(m.group(2))
                picks.append({"points": int(m.group(1)),
                              "driver": driver,
                              "position": int(m.group(3))})

        if len(picks) < SPRINT_TIP_SIZE:
            continue  # keine Sprint-Nachricht, ältere prüfen

        problems = []
        if unknown:
            problems.append("Sprint: unbekannte Namen: " + ", ".join(unknown))
        if sorted(p["points"] for p in picks) != list(range(1, SPRINT_TIP_SIZE + 1)):
            problems.append("Sprint: Punkte nicht genau 1–5")
        if len({p["driver"] for p in picks}) < len(picks):
            problems.append("Sprint: Fahrer doppelt")
        if len({p["position"] for p in picks}) < len(picks):
            problems.append("Sprint: Platzierung doppelt")
        return picks, problems

    return None, []

# --------------------------------------------------------------------------
# 3. Nachrichten Rennen zuordnen
# --------------------------------------------------------------------------
def assign_to_races(messages: list[Message], deadlines: list[RaceDeadline]):
    """Jede Nachricht gehört zum nächsten Rennen, dessen Tippschluss noch nicht vorbei ist.
    Gibt {(season, round, user): [Nachrichten]} zurück."""
    assigned: dict[tuple, dict[str, list[Message]]] = {}
    for msg in messages:
        user = SENDER_TO_USER.get(msg.sender)
        if user is None:
            continue  # unbekannter Absender, z. B. Systemmeldungen
        race = next((d for d in deadlines if msg.time < d.deadline), None)
        if race is None:
            continue  # nach dem letzten Rennen
        try:
            assigned.setdefault((race.season, race.round, user), {})[race.session].append(msg)
        except KeyError:
            assigned.setdefault((race.season, race.round, user), {})[race.session] = [msg]
    return assigned


# --------------------------------------------------------------------------
# 4. Tipp aus dem Text lesen  (HIER an euer Format anpassen)
# --------------------------------------------------------------------------
# "1. Lando" oder "1) Lando"
# "1. Lando" oder "1) Lando"
POSITION_LINE = re.compile(r"^\s*(\d{1,2})\s*[.)]\s*(.+?)\s*$")
# "DoD: Carlos", "DotD: Carlos", "Driver of the Day: Carlos",
# "Fastest Lap: Lando", "Pit Strategy: M-S-M"
FIELD_KEYS = {
    "dod": "dod", "dotd": "dod", "driver of the day": "dod",
    "fastest lap": "fastest lap", "fast lap": "fastest lap",
    "pit strategy": "pit strategy", "strategy": "pit strategy",
    "pit staretgy": "pit strategy", "pit": "pit strategy",
    "pole": "pole", "pole position": "pole", "pole sitter": "pole",
    "sprint pole": "sprint pole",
    "bold prediction": "bold prediction",
    "underperformer": "underperformer",
    "overperformer": "overperformer",
}

FIELD_LINE = re.compile(
    r"^\s*(" + "|".join(re.escape(k) for k in FIELD_KEYS) + r")\s*:\s*(.+?)\s*$",
    re.IGNORECASE,
)

def _driver(name: str) -> str | None:
    return DRIVER_ALIASES.get(name.strip().lower())


# Sessions in zeitlicher Reihenfolge eines Wochenendes
SESSION_ORDER = ["Sprint Shootout", "Sprint Qualifying", "Sprint", "Qualifying", "Race"]
# Vor welcher Session ein Feld spätestens abgegeben sein muss (Standard: Rennstart)
FIELD_DEADLINE = {"sprint pole": "Sprint Qualifying", "pole": "Qualifying"}


def _in_time(field: str, phase: str) -> bool:
    """Eine Nachricht in Phase X wurde vor Session X geschickt."""
    deadline = FIELD_DEADLINE.get(field, "Race")
    return SESSION_ORDER.index(phase) <= SESSION_ORDER.index(deadline)


def parse_race_guess(phases: dict[str, list[Message]]) -> tuple[dict | None, str]:
    """Top 10 aus der neuesten Nachricht mit 10 Platzierungen,
    jedes Zusatzfeld aus der neuesten rechtzeitig geschickten Nachricht."""
    timeline = sorted(
        ((phase, msg) for phase, msgs in phases.items() for msg in msgs),
        key=lambda item: item[1].time,
    )

    top10, unknown, fields, late = None, [], {}, set()
    for phase, msg in timeline:
        positions, msg_unknown = {}, []
        for line in msg.text.splitlines():
            if SPRINT_LINE.match(line):
                continue  # gehört zum Sprint-Tipp
            if m := POSITION_LINE.match(line):
                driver = _driver(m.group(2))
                if driver is None:
                    msg_unknown.append(m.group(2))
                positions[int(m.group(1))] = driver
            elif m := FIELD_LINE.match(line):
                field = FIELD_KEYS[m.group(1).lower()]
                if _in_time(field, phase):
                    fields[field] = m.group(2)   # spätere Nachricht überschreibt
                else:
                    late.add(field)

        if len(positions) >= 10:  # vollständiger Renn-Tipp ersetzt ältere
            top10 = [positions.get(i) for i in range(1, 11)]
            unknown = msg_unknown

    if top10 is None and not fields:
        return None, "kein Tipp erkannt"

    strategy_text = fields.get("pit strategy", "")
    guess = {
        "top10": top10 or [None] * 10,
        "pole": _driver(fields.get("pole", "")),
        "sprint_pole": _driver(fields.get("sprint pole", "")),
        "dod": _driver(fields.get("dod", "")),
        "fastest_lap": _driver(fields.get("fastest lap", "")),
        "underperformer": _driver(fields.get("underperformer", "")),
        "overperformer": _driver(fields.get("overperformer", "")),
        "bold_prediction": fields.get("bold prediction"),
        "pit_strategy": [COMPOUNDS.get(c.strip().upper())
                         for c in strategy_text.split("-") if c.strip()],
    }

    problems = []
    if unknown:
        problems.append("unbekannte Namen: " + ", ".join(unknown))
    if None in guess["top10"] or len(set(guess["top10"])) < 10:
        problems.append("Top 10 unvollständig oder doppelt")
    if guess["dod"] is None:
        problems.append("DoD fehlt/unbekannt")
    if guess["fastest_lap"] is None:
        problems.append("Fastest Lap fehlt/unbekannt")
    if not guess["pit_strategy"] or None in guess["pit_strategy"]:
        problems.append("Pit Strategy unklar")
    if missing_late := sorted(late - fields.keys()):
        problems.append("zu spät, ignoriert: " + ", ".join(missing_late))

    return guess, "ok" if not problems else "; ".join(problems)

def parse_guess(phases: dict[str, list[Message]]) -> tuple[dict | None, str]:
    guess, status = parse_race_guess(phases)
    problems = [] if status == "ok" else [status]

    sprint_msgs = phases.get("Sprint Qualifying", []) + phases.get("Sprint", [])
    sprint, sprint_problems = parse_sprint_guess(sprint_msgs)
    problems += sprint_problems

    if guess is None and sprint is None:
        return None, "kein Tipp erkannt"
    guess = guess or {}
    guess["sprint"] = sprint
    return guess, "ok" if not problems else "; ".join(problems)

# --------------------------------------------------------------------------
# 5. Ergebnis zum Prüfen speichern
# --------------------------------------------------------------------------
def write_review(assigned, path: str = REVIEW_FILE) -> None:
    entries = []
    for (season, round_, user), msgs in sorted(assigned.items()):
        guess, status = parse_guess(msgs)
        entries.append({
            "season": season, "round": round_, "user": user,
            "status": status, "guess": guess,
        })
    with open(path, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)

    unclear = sum(e["status"] != "ok" for e in entries)
    print(f"{len(entries)} Tipps geschrieben, davon {unclear} unklar -> {path} prüfen")


# --------------------------------------------------------------------------
# 6. Geprüfte Datei in die Datenbank schreiben
# --------------------------------------------------------------------------
def import_reviewed(path: str = REVIEW_FILE) -> None:
    from app import create_app
    from backend.app.models import db, Guess, Race, Season, User

    app = create_app()
    with app.app_context():
        with open(path, encoding="utf-8") as f:
            entries = json.load(f)

        imported = 0
        for e in entries:
            if e["status"] != "ok":
                continue  # nur geprüfte Einträge (Status nach Korrektur auf "ok" setzen)
            user = User.query.filter_by(name=e["user"]).first()
            season = Season.query.filter_by(year=e["season"]).first()
            race = season and Race.query.filter_by(season=season.id, round=e["round"]).first()
            if not user or not race:
                print(f"Übersprungen (User/Rennen fehlt): {e['user']} {e['season']}/{e['round']}")
                continue

            guess = Guess.query.filter_by(user_id=user.id, race_id=race.id, group_id=GROUP_ID).first()
            if guess is None:
                guess = Guess(user_id=user.id, race_id=race.id, group_id=GROUP_ID)
                db.session.add(guess)
            guess.guess_data = json.dumps(e["guess"])
            imported += 1

        db.session.commit()
        print(f"{imported} Tipps importiert")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--import":
        import_reviewed()
    elif len(sys.argv) > 1:
        msgs = parse_export(sys.argv[1])
        print(f"{len(msgs)} Nachrichten gelesen")
        write_review(assign_to_races(msgs, load_deadlines(SEASONS)))
    else:
        print(__doc__)