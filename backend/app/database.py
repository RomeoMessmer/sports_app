import os
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate, upgrade

db = SQLAlchemy()
migrate = Migrate()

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