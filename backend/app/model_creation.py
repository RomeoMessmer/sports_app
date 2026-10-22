import json
from typing import List

import fastf1

from app.models import Track, Season, Race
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
    db.session.commit()
    return track


def create_tracks(tracks: List[Track]):
    db.session.bulk_save_objects(tracks)


def create_season(year: int):
    season_events = fastf1.get_event_schedule(year)

    number_of_sprints = 0
    for counter, event in season_events.Session3.items():
        if event == 'Sprint':
            number_of_sprints += 1

    season = Season(
        year=year,
        number_of_races=season_events.shape[0] - 1,
        number_of_sprints=number_of_sprints,
        standings=json.dumps({})
    )
    db.session.add(season)
    db.session.commit()
    print("nach commit:", repr(season.standings))

    add_races_for_season(year, season)
    print("nach add_races:", repr(season.standings))

    return season


def add_races_for_season(year, season):
    tracks = []
    i = 1
    while True:
        try:
            race = fastf1.get_session(year, i, 'Race').event
            track = create_track(race.EventName, race.Country, race.Location)
            tracks.append(track)
            is_sprint = race.Session2 == 'Sprint Qualifying'
            new_race = Race(season=season.id,
                            track=track.id,
                            round=i,
                            finished=False,
                            is_sprint=is_sprint,
                            deadline_sprint_quali=race.Session2DateUtc if is_sprint else None,
                            deadline_sprint=race.Session3DateUtc if is_sprint else None,
                            deadline_quali=race.Session4DateUtc,
                            deadline_race=race.Session5DateUtc)
            db.session.add(new_race)
            db.session.commit()
            i = i + 1
        except ValueError:
            break