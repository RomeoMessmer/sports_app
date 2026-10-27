from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager

from app.routes import register_routes
from app.database import init_db
from app.results import init_app

from app.database import prepare_db
from .config import Config

jwt = JWTManager()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    jwt.init_app(app)
    CORS(app, origins=[app.config["FRONTEND_ORIGIN"]], supports_credentials=True)

    from app.auth.auth import auth_bp
    from app.route_config.home import home_bp
    from app.route_config.groups import group_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(group_bp)
    app.register_blueprint(home_bp)

    # Initialize DB
    init_db(app)

    # Register route_config
    register_routes(app)

    return app

@jwt.user_lookup_loader
def load_user(_jwt_header, jwt_data):
    from app.models import User
    from app.database import db
    return db.session.get(User, int(jwt_data["sub"]))

if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        prepare_db()
        init_app()
    app.run(debug=True, use_reloader=False)
