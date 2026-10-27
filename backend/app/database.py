import os

from flask import app
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate, upgrade

# Source - https://stackoverflow.com/a/62651160
# Posted by dnmxm, modified by community. See post 'Timeline' for change history
# Retrieved 2026-10-27, License - CC BY-SA 4.0

from sqlalchemy import MetaData
from flask_sqlalchemy import SQLAlchemy

convention = {
    "ix": 'ix_%(column_0_label)s',
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s"
}

metadata = MetaData(naming_convention=convention)
db = SQLAlchemy(metadata=metadata)

migrate = Migrate(render_as_batch=True)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
MIGRATIONS_DIR = os.path.join(BASE_DIR, "migrations")


def clear_all_tables():
    for table in reversed(db.metadata.sorted_tables):
        db.session.execute(table.delete())
    db.session.commit()


def init_db(app):
    # SQLALCHEMY_DATABASE_URI wie bisher setzen
    db.init_app(app)
    migrate.init_app(app, db, directory=MIGRATIONS_DIR, render_as_batch=True)

    from app import models  # noqa: F401  registriert die Tabellen


def prepare_db():
    upgrade(directory=MIGRATIONS_DIR)
    if os.getenv("RESET_DB") == "1":
        clear_all_tables()