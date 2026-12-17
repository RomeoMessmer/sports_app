import logging
import os

from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.schedulers.background import BackgroundScheduler
from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from app.cli import register_cli
from app.config import Config
from app.database import init_db, prepare_db
from app.demo import block_changes
from app.limiter import limiter
from app.results import init_app, run_updates

jwt = JWTManager()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    proxies = app.config["TRUSTED_PROXIES"]
    if proxies:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=proxies, x_proto=proxies)

    jwt.init_app(app)
    limiter.init_app(app)
    CORS(app, origins=[app.config["FRONTEND_ORIGIN"]], supports_credentials=True)

    from app.auth.auth import auth_bp
    from app.route_config.admin import admin_bp
    from app.route_config.home import home_bp
    from app.route_config.groups import group_bp
    app.register_blueprint(admin_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(group_bp)
    app.register_blueprint(home_bp)
    register_cli(app)
    app.before_request(block_changes)

    @app.errorhandler(HTTPException)
    def json_error(error):
        # abort(400, description="...") als JSON, damit das Frontend die Meldung anzeigen kann
        return {"message": error.description}, error.code

    @app.errorhandler(429)
    def too_many_requests(_error):
        return {"message": "Zu viele Versuche. Bitte warte etwas und versuche es dann erneut."}, 429

    # Initialize DB
    init_db(app)

    return app

@jwt.user_lookup_loader
def load_user(_jwt_header, jwt_data):
    from app.models import User
    from app.database import db
    user = db.session.get(User, int(jwt_data["sub"]))
    # Token von vor dem letzten Passwortwechsel: None führt zu 401
    if user is None or jwt_data.get("ver", 0) != user.token_version:
        return None
    return user

def start_scheduler(app, run_now=False):
    """Stündlicher Abruf. run_now: auch die Einrichtung beim Start im Hintergrund erledigen."""
    # Der Debug-Reloader startet die App zweimal – nur im eigentlichen Prozess starten
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return

    # Ein Thread: Einrichtung und Abruf laufen nie gleichzeitig
    scheduler = BackgroundScheduler(timezone="UTC", executors={"default": ThreadPoolExecutor(1)})

    def job():
        with app.app_context():
            run_updates()

    def first_run():
        with app.app_context():
            init_app()

    if run_now:
        scheduler.add_job(first_run, id="init")
    # stündlich um :05
    scheduler.add_job(job, "cron", minute=5, id="update-results", max_instances=1, coalesce=True)
    scheduler.start()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    app = create_app()
    with app.app_context():
        prepare_db()
        start_scheduler(app)
        init_app()
    app.run(debug=os.getenv("FLASK_DEBUG") == "1", use_reloader=False)
