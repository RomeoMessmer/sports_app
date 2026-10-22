from app.database import db
from app.models import Race, Season

_race_id: int | None = None


def refresh() -> None:
    """Nach jeder Auswertung und beim App-Start aufrufen."""
    global _race_id
    race = (
        Race.query
        .join(Season, Race.season == Season.id)
        .filter(Race.finished == False, Season.finished == False)
        .order_by(Season.year, Race.round)
        .first()
    )
    _race_id = race.id if race else None


def get() -> Race | None:
    """Liefert das nächste Rennen, frisch aus der aktuellen Session."""
    if _race_id is None:
        return None
    return db.session.get(Race, _race_id)


def get_id() -> int | None:
    return _race_id