class Config:
    SECRET_KEY = "devkey"  # change in production
    SQLALCHEMY_DATABASE_URI = "sqlite:///f1_game.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
