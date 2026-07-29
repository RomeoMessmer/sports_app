from flask import Flask
from routes import register_routes
from database import init_db

def create_app():
    app = Flask(__name__)
    app.config.from_object("config.Config")

    # Initialize DB
    init_db(app)

    # Register routes
    register_routes(app)

    return app

if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)
