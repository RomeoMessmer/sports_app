import json
from datetime import datetime, timezone


import fastf1
from fastf1.exceptions import DataNotLoadedError
from pandas import Series
from sqlalchemy.exc import IntegrityError
from fastf1.core import Session, SessionResults

from app.database import db
from app.models import Season, Track, Race, Driver, DriverNumber
from app.model_creation import create_track, create_tracks, create_season, create_new_group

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
def get_race_results(year: Season, race: Race):
    results_for_gp = get_sprint_results(year=year, race=race)
    results_for_gp, session = get_race_data(year=year, race=race, results_for_gp=results_for_gp)
    results_for_gp = get_lap_data(session, results_for_gp)
    results_for_gp = get_quali_results(year, race, results_for_gp)

    return results_for_gp

def get_race_data(year: Season, race: Race, results_for_gp: dict):
    session = fastf1.get_session(year.year, race.round, "Race")
    session.load(telemetry=False, laps=True, weather=False)
    add_new_drivers(session, season=year)
    results = session.results.Points
    results_for_gp["top10"] = [driver for driver, _ in results.head(10).items()]
    calculate_standings(year, results)
    return results_for_gp, session

def get_quali_results(year: Season, race: Race, results_for_gp: dict):
    if not results_for_gp["top10"]:
        pass
    else:
        session = fastf1.get_session(year.year, race.round, 'Qualifying')
        session.load(telemetry=False, laps=False, weather=False)
        results_quali = session.results.sort_values(by='Position', ascending=True)
        results_for_gp["pole"] = results_quali['DriverNumber'].tolist()[0]
    return results_for_gp

def get_sprint_results(year: Season, race: Race):
    if not race.is_sprint:
        return {}
    try:
        sprint_quali = fastf1.get_session(year.year, race.round, 'Sprint Qualifying')
        sprint_quali.load(telemetry=False, laps=False, weather=False)
        sprint_quali_results = sprint_quali.results.sort_values(by='Position', ascending=True)
        sprint_quali_results = sprint_quali_results['DriverNumber'].tolist()[:1][0]
        sprint = fastf1.get_session(year.year, race.round, 'Sprint')
        sprint.load(telemetry=False, laps=False, weather=False)
        sprint_results = sprint.results.sort_values(by='Position', ascending=True)
        sprint_results = sprint_results['DriverNumber'].tolist()
        for index, drivers_that_scored in enumerate(sprint_results):
            if index >= 8:
                break
            standings = json.loads(year.standings)
            try:
                standings[str(drivers_that_scored)] += 8 - index
            except KeyError:
                standings[str(drivers_that_scored)] = 8 - index
            year.standings = json.dumps(standings)
        results_for_gp = {"sprint_pole": sprint_quali_results, "sprint_results": sprint_results}
        return results_for_gp
    except IndexError:
        return {}

def get_lap_data(session: Session, results_for_gp=None):
    if results_for_gp is None:
        results_for_gp = {}
    try:
        laps = session.laps
        valid_laps = laps[laps['LapTime'].notnull()]
        fastest_lap = valid_laps['LapTime'].idxmin()
        fastest_lap_driver = valid_laps.loc[fastest_lap]['DriverNumber']
        drivers = session.drivers
        pits = []
        for driver in drivers:
            d_laps = laps.pick_driver(driver)
            strategy = d_laps['Compound'].unique().tolist()
            if strategy not in pits and len(strategy) >= 2:
                pits.append(strategy)
        results_for_gp["fastest_lap"] = fastest_lap_driver
        results_for_gp["pit_strategies"] = pits
        return results_for_gp
    except DataNotLoadedError:
        return results_for_gp

def calculate_standings(season: Season, results: Series):
    standings = json.loads(season.standings or "{}")

    for driver, points in results.items():
        standings[driver] = standings.get(driver, 0) + points

    season.standings = json.dumps(standings)
    db.session.commit()

"""
Adds new drivers to the database
"""
def add_new_drivers(session: Session, season: Season):
    for driver in session.drivers:
        driver_to_add = session.get_driver(driver)
        drivers_stored_general = (Driver.query.filter(Driver.name == driver_to_add.FullName).first())
        drivers_stored_season = (DriverNumber.query.filter(DriverNumber.number == driver)).first()
        try:
            if drivers_stored_general is None:
                new_driver = Driver(name=driver_to_add.FullName, headshot_url=driver_to_add.HeadshotUrl, code=driver_to_add.Abbreviation)
                db.session.add(new_driver)
                db.session.commit()
                drivers_stored_general = new_driver
            if drivers_stored_season is None:
                new_driver_season = DriverNumber(driver=drivers_stored_general, season=season, number=driver_to_add.DriverNumber)
                db.session.add(new_driver_season)
                standings = json.loads(season.standings)
                standings[str(driver)] = 0
                season.standings = json.dumps(standings)
        except IntegrityError:
            db.session.rollback()
            continue
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            continue

"""
Puts the received standings in order
"""
def get_driver_standings_order(standings: dict):
    sorted_standings = [k for k, v in sorted(standings.items(), key=lambda x: x[1], reverse=True)]
    return sorted_standings

"""
Fetches the results of the 2024 season and onward and puts them in the DB
"""
def init_app():
    year = 2026
    seasons_left_for_calculation = True
    create_new_group(name="Global Group", password=None, user=None)
    while seasons_left_for_calculation:
        if fastf1.get_event_schedule(year).empty:
            seasons_left_for_calculation = False
        else:
            season = Season.query.filter(Season.year == year).first()
            if season is None:
                season = create_season(year)
            elif season.standings is None:
                season.standings = json.dumps({})
                db.session.commit()

            for race in range(season.number_of_races + 1):
                try:
                    new_race = Race.query.filter(Race.season == season.id, Race.round == race).first()
                    if new_race is None or not race_finished(new_race):
                        pass
                    else:
                        results_data = get_race_results(season, new_race)
                        new_race.result = json.dumps(results_data)
                        new_race = race_finished(new_race)
                        db.session.add(new_race)
                        db.session.commit()
                except (ValueError, DataNotLoadedError):
                    continue
            year = year + 1

def race_finished(race: Race):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    race.finished = race.deadline_race is not None and race.deadline_race < now
    return race

