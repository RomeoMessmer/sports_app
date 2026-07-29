from sqlalchemy import Table

from database import db

user_group = db.Table(
    "user_group",
    db.Column("user_id", db.Integer, db.ForeignKey("user.id")),
    db.Column("group_id", db.Integer, db.ForeignKey("group.id"))
)

class Group(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True)
    standings = db.Column(db.String(500))
    user_standings = db.Column(db.String(500))
    currentSeason = db.Column(db.Integer, db.ForeignKey("season.id"))
    currentRace = db.Column(db.Integer, db.ForeignKey("race.id"))
    password = db.Column(db.String(80))
    users = db.relationship("User", secondary=user_group, back_populates="groups")


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True)
    password = db.Column(db.String(80))
    championships = db.Column(db.Integer)
    groups = db.relationship("Group", secondary=user_group, back_populates="users")


class Driver(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    driver_number = db.Column(db.String(10), unique=True)
    name = db.Column(db.String(80), unique=True)
    headshot_url = db.Column(db.String(500))

class Team(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True)
    points = db.Column(db.Integer)

class Season(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    year = db.Column(db.Integer)
    champion_driver = db.Column(db.Integer, db.ForeignKey("driver.id"))
    champion_team = db.Column(db.Integer, db.ForeignKey("team.id"))
    finished = db.Column(db.Boolean)
    standings = db.Column(db.String(500))

class Track(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True)
    country = db.Column(db.String(80))
    city = db.Column(db.String(80), unique=True)

class Race(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    season = db.Column(db.Integer, db.ForeignKey("season.id"))
    round = db.Column(db.Integer)
    track = db.Column(db.Integer, db.ForeignKey("track.id"))
    result = db.Column(db.String(500))
    finished = db.Column(db.Boolean)

class Guess(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    race_id = db.Column(db.Integer, db.ForeignKey("race.id"))
    group_id = db.Column(db.Integer, db.ForeignKey("group.id"))
    guess_data = db.Column(db.String(500))