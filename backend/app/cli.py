# app/cli.py
import click
from app.auth.auth import set_password
from app.models import db, Guess, Race, Season, User
from app.scoring import score_race, rescore_season
from app.results import ResultsIncomplete, reload_result, run_updates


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

    @app.cli.command("set-password")
    @click.argument("username")
    @click.password_option(prompt="Neues Passwort", confirmation_prompt="Passwort wiederholen")
    def set_password_command(username, password):
        user = User.query.filter_by(username=username).first()
        if user is None:
            raise click.ClickException(f"User '{username}' gibt es nicht")
        try:
            set_password(user, password)
        except ValueError as error:
            raise click.ClickException(str(error))
        db.session.commit()
        click.echo(f"Passwort von {username} geändert (Login-E-Mail: {user.email})")

    @app.cli.command("update-results")
    def update_results():
        done = run_updates()
        click.echo("Aktualisiert: " + (", ".join(done) if done else "nichts fällig"))

    @app.cli.command("reload-results")
    @click.argument("year", type=int)
    @click.argument("rounds", type=int, nargs=-1)
    def reload_results(year, rounds):
        """Ergebnisse neu laden und auswerten: alle Rennen eines Jahres oder nur ROUNDS."""
        season = Season.query.filter_by(year=year).first()
        if season is None:
            raise click.ClickException(f"Saison {year} gibt es nicht")
        races = Race.query.filter_by(season=season.id, finished=True).order_by(Race.round)
        for race in races.all():
            if rounds and race.round not in rounds:
                continue
            try:
                changed = reload_result(season, race)
            except ResultsIncomplete as reason:
                db.session.rollback()
                click.echo(f"Runde {race.round}: nicht geändert, {reason}")
                continue
            click.echo(f"Runde {race.round}: " + (", ".join(changed) + " korrigiert" if changed else "unverändert"))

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