from datetime import datetime, timezone

from app.database import db

user_group = db.Table(
    "user_group",
    db.Column("user_id", db.Integer, db.ForeignKey("user.id")),
    db.Column("group_id", db.Integer, db.ForeignKey("group.id")),
    extend_existing=True
)

driver_season = db.Table(
    "driver_season",
    db.Column("driver_id", db.Integer, db.ForeignKey("driver.id")),
    db.Column("season_id", db.Integer, db.ForeignKey("season.id")),
    db.Column("driver_number", db.String(10), unique=True),
    extend_existing=True
)

class Driver(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True)
    code = db.Column(db.String(80), unique=True)
    headshot_url = db.Column(db.String(500))

    season_numbers = db.relationship(
        "DriverNumber", back_populates="driver", cascade="all, delete-orphan"
    )

    def number_in(self, season_id):
        for dn in self.season_numbers:
            if dn.season_id == season_id:
                return dn.number
        return None

    def drove_for(self, season_id):
        for dn in self.season_numbers:
            if dn.season_id == season_id:
                return dn.team.name if dn.team else None
        return None


class Season(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    year = db.Column(db.Integer, unique=True)
    number_of_races = db.Column(db.Integer)
    number_of_sprints = db.Column(db.Integer)
    champion_driver = db.Column(db.Integer, db.ForeignKey("driver.id"))
    champion_team = db.Column(db.Integer, db.ForeignKey("team.id"))
    finished = db.Column(db.Boolean)  # True = die App zeigt schon die nächste Saison (app/seasons.py)
    standings = db.Column(db.JSON, default=dict)

    driver_numbers = db.relationship(
        "DriverNumber", back_populates="season", cascade="all, delete-orphan"
    )

    @property
    def next_race(self):
        return (
            Race.query
            .filter(Race.season == self.id, Race.finished.is_(False))
            .order_by(Race.round)
            .first()
        )


class DriverNumber(db.Model):
    __tablename__ = "driver_number"

    driver_id = db.Column(
        db.Integer, db.ForeignKey("driver.id", ondelete="CASCADE"), primary_key=True
    )
    season_id = db.Column(
        db.Integer, db.ForeignKey("season.id", ondelete="CASCADE"), primary_key=True
    )
    number = db.Column(db.String(20), nullable=False)  # eindeutig pro Saison, siehe unten
    team_id = db.Column(db.Integer, db.ForeignKey("team.id"))

    driver = db.relationship("Driver", back_populates="season_numbers")
    season = db.relationship("Season", back_populates="driver_numbers")
    team = db.relationship("Team", back_populates="season_entries")

    __table_args__ = (
        db.UniqueConstraint("season_id", "number", name="uq_season_number"),
        db.CheckConstraint("number BETWEEN 1 AND 99", name="ck_number_range"),
    )

class Group(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True)
    standings = db.Column(db.JSON, default=list)
    user_standings = db.Column(db.JSON, default=dict)
    password = db.Column(db.String(80))
    users = db.relationship("User", secondary=user_group, back_populates="groups")

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    is_admin = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    # wird bei jedem Passwortwechsel erhöht, ältere Tokens sind dann ungültig
    token_version = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    username = db.Column(db.String(80), unique=True)
    password = db.Column(db.String(80))
    email = db.Column(db.String(80), unique=True)
    championships = db.Column(db.Integer)
    groups = db.relationship("Group", secondary=user_group, back_populates="users")

class Team(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True)
    team_color = db.Column(db.String(80))
    season_entries = db.relationship("DriverNumber", back_populates="team")

    def drivers_in(self, season_id):
        return [e.driver for e in self.season_entries if e.season_id == season_id]

class Track(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80))
    country = db.Column(db.String(80))
    city = db.Column(db.String(80), unique=True)

class Race(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    season = db.Column(db.Integer, db.ForeignKey("season.id"))
    round = db.Column(db.Integer)
    track = db.Column(db.Integer, db.ForeignKey("track.id"))
    result = db.Column(db.JSON)
    finished = db.Column(db.Boolean, default=False)

    is_sprint = db.Column(db.Boolean)
    deadline_sprint_quali = db.Column(db.DateTime)
    deadline_sprint = db.Column(db.DateTime)
    deadline_quali = db.Column(db.DateTime)
    deadline_race = db.Column(db.DateTime)

    @property
    def get_race_name(self):
        return db.session.get(Track, self.track).name

class Guess(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    race_id = db.Column(db.Integer, db.ForeignKey("race.id"), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey("group.id"), nullable=False)
    season_id = db.Column(db.Integer, db.ForeignKey("season.id"), nullable=False)
    completed = db.Column(db.Boolean, default=False)
    judgments = db.Column(db.JSON, default=dict)

    race_guess = db.Column(db.JSON)    # top10, pole, fastestLap, pitStrategy, dod, boldPrediction
    sprint_guess = db.Column(db.JSON)  # nur an Sprintwochenenden

    points = db.Column(db.Integer)     # wird nach dem Rennen gesetzt
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc),
                           onupdate=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        db.UniqueConstraint("user_id", "race_id", "group_id", name="uq_guess_user_race_group"),
    )