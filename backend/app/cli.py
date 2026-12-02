# app/cli.py
import click
from app.models import db, Guess, Race, Season, User
from app.scoring import score_race, rescore_season
from app.results import check_for_results


def register_cli(app):
    @app.cli.command("make-admin")
    @click.argument("username")
    def make_admin(username):
        user = User.query.filter_by(username=username).first()
        if user is None:
            raise click.ClickException(f"User '{username}' gibt es nicht")
        user.is_admin = True
        db.session.commit()
        click.echo(f"{username} ist jetzt Admin")

    @app.cli.command("update-results")
    def update_results():
        done = check_for_results()
        click.echo("Ausgewertet: " + (", ".join(done) if done else "nichts fällig"))

    @app.cli.command("rescore")
    @click.argument("year", type=int)
    def rescore(year):
        season = Season.query.filter_by(year=year).first()
        if season is None:
            raise click.ClickException(f"Saison {year} gibt es nicht")
        click.echo(f"{rescore_season(season.id)} Rennen neu ausgewertet")

    @app.cli.command("judge")
    @click.argument("guess_id", type=int)
    @click.argument("field")
    @click.argument("value", type=click.BOOL)
    def judge(guess_id, field, value):
        guess = db.session.get(Guess, guess_id)
        if guess is None:
            raise click.ClickException(f"Tipp {guess_id} gibt es nicht")
        guess.judgments = {**(guess.judgments or {}), field: value}
        db.session.commit()
        score_race(db.session.get(Race, guess.race_id))
        click.echo(f"Tipp {guess_id}: {field} = {value}")