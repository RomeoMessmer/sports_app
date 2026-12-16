from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from app.models import Track, Season, Race, Group, User
from app.database import db


def create_track(name: str, country: str, city: str):
    track_by_city = Track.query.filter_by(city=city).first()
    track_by_name = Track.query.filter_by(name=name).first()
    if track_by_city is None and track_by_name is None:
        track = Track(name=name, country=country, city=city)
    else:
        track = track_by_name if track_by_city is None else track_by_city
        track.name = name
        track.country = country
        track.city = city
    db.session.add(track)
    db.session.flush()
    return track


def create_season(year: int, schedule) -> Season:
    """Legt Saison und Rennen aus dem FastF1-Kalender an. Speichern (commit) muss der Aufrufer."""
    season = Season(
        year=year,
        number_of_races=len(schedule),
        number_of_sprints=int((schedule["Session2"] == "Sprint Qualifying").sum()),
        standings={},
        finished=False,
    )
    db.session.add(season)
    db.session.flush()

    for _, event in schedule.iterrows():
        track = create_track(event["EventName"], event["Country"], event["Location"])
        is_sprint = event["Session2"] == "Sprint Qualifying"
        db.session.add(Race(
            season=season.id,
            track=track.id,
            round=int(event["RoundNumber"]),
            finished=False,
            is_sprint=is_sprint,
            deadline_sprint_quali=event["Session2DateUtc"].to_pydatetime() if is_sprint else None,
            deadline_sprint=event["Session3DateUtc"].to_pydatetime() if is_sprint else None,
            deadline_quali=event["Session4DateUtc"].to_pydatetime(),
            deadline_race=event["Session5DateUtc"].to_pydatetime(),
        ))
    db.session.flush()
    return season


def create_new_group(name: str, password: str | None = None, user: User | None = None) -> Group | None:
    if Group.query.filter_by(name=name).first() is not None:
        return None

    group = Group(
        name=name,
        password=generate_password_hash(password) if password else None,
    )

    if user is not None:
        group.users.append(user)

    db.session.add(group)
    try:
        db.session.commit()
    except IntegrityError:  # z. B. gleicher Name parallel angelegt
        db.session.rollback()
        return None

    return group
