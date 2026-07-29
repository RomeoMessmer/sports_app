import json

import fastf1
from sqlalchemy.exc import IntegrityError
from fastf1.core import Session

from database import db
from models import Season, Track, Race, Driver

"""
Fetches the races for a new season and adds them to the database
"""
def start_new_season(season):
    new_season = Season(year=season, finished=False, standings=json.dumps({}))
    db.session.add(new_season)
    db.session.commit()
    schedule = fastf1.get_event_schedule(season)
    races = schedule[['RoundNumber', 'Country', 'Location', 'EventName']].values.tolist()[1:]
    for race in races:
        if race[0] == 0:
            continue
        try:
            new_track = Track(name=race[3], country=race[1], city=race[2])
            db.session.add(new_track)
            db.session.commit()
            new_race = Race(season=new_season.id, track=new_track.id, round=race[0], finished=False)
            db.session.add(new_race)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            continue
    return races

"""
Fetches results for all of the races that have happened in the season
"""
def get_race_results(year, round):
    results_for_gp = {}
    is_sprint = False
    try:
        sprint_quali = fastf1.get_session(year.year, round, 'Sprint Qualifying')
        sprint_quali.load(telemetry=False, laps=False, weather=False)
        sprint_quali_results = sprint_quali.results.sort_values(by='Position', ascending=True)
        sprint_quali_results = sprint_quali_results['DriverNumber'].tolist()[:1][0]
        sprint = fastf1.get_session(year.year, round, 'Sprint')
        sprint.load(telemetry=False, laps=False, weather=False)
        sprint_results = sprint.results.sort_values(by='Position', ascending=True)
        sprint_results = sprint_results['DriverNumber'].tolist()
        for index, drivers_that_scored in enumerate(sprint_results):
            if index >= 8:
                break
            standings = json.loads(year.standings)
            standings[str(drivers_that_scored)] += 8 - index
            year.standings = json.dumps(standings)
        is_sprint = True
        results_for_gp = {"sprint_pole": sprint_quali_results, "sprint_results": sprint_results}
    except ValueError:
        pass
    session = fastf1.get_session(year.year, round, 'Race')
    session.load(telemetry=False, laps=True, weather=False)
    add_new_drivers(session, season=year)
    results = session.results.sort_values(by='Position', ascending=True)
    laps = session.laps
    valid_laps = laps[laps['LapTime'].notnull()]
    fastest_lap = valid_laps['LapTime'].idxmin()
    fastest_lap_driver = valid_laps.loc[fastest_lap]['DriverNumber']
    results = results['DriverNumber'].tolist()[:10]
    drivers = session.drivers
    pits = []
    for driver in drivers:
        d_laps = laps.pick_driver(driver)
        strategy = d_laps['Compound'].unique().tolist()
        if strategy not in pits and len(strategy) >= 2:
            pits.append(strategy)
    session = fastf1.get_session(year.year, round, 'Qualifying')
    session.load(telemetry=False, laps=False, weather=False)
    results_quali = session.results.sort_values(by='Position', ascending=True)
    pole = results_quali['DriverNumber'].tolist()[0]
    points = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1]
    for index, drivers_that_scored in enumerate(results):
        standings = json.loads(year.standings)
        standings[str(drivers_that_scored)] += points[index]
        year.standings = json.dumps(standings)
    results_for_gp["is_sprint"] = is_sprint
    results_for_gp["top10"] = results
    results_for_gp["pole"] = pole
    results_for_gp["fastest_lap"] = fastest_lap_driver
    results_for_gp["pit_strategies"] = pits
    return results_for_gp

"""
Adds new drivers to the database
"""
def add_new_drivers(session: Session, season: Season):
    for driver in session.drivers:
        driver_to_add = session.get_driver(driver)
        drivers_stored = (Driver.query.filter(Driver.driver_number == driver)).all()
        if len(drivers_stored) == 0:
            new_driver = Driver(driver_number=driver, name=driver_to_add.FullName, headshot_url=driver_to_add.HeadshotUrl)
            standings = json.loads(season.standings)
            standings[str(driver)] = 0
            season.standings = json.dumps(standings)
            db.session.add(new_driver)
            db.session.commit()

"""
Puts the received standings in order
"""
def get_driver_standings_order(standings: dict):
    sorted_standings = [k for k, v in sorted(standings.items(), key=lambda x: x[1], reverse=True)]
    return sorted_standings


