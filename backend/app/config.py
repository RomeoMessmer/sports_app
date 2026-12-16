import os
from datetime import timedelta

from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent  # Ordner, in dem diese Datei liegt (app/)
DB_PATH = BASE_DIR / "instance" / "f1_game.db"

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "devkey")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", f"sqlite:///{DB_PATH}")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_SECRET_KEY = os.environ["JWT_SECRET_KEY"]
    # Das Frontend schickt das Token per HTTP-Interceptor als "Authorization: Bearer ..."
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=1)

    # Ohne Einladungscode ist die Registrierung geschlossen
    INVITE_CODE = os.getenv("INVITE_CODE", "").strip()

    # Anzahl der Reverse Proxys (nginx, Caddy) vor der App. Nur dann wird X-Forwarded-For vertraut,
    # sonst könnte jeder seine IP-Adresse fälschen und die Begrenzung der Login-Versuche umgehen.
    TRUSTED_PROXIES = int(os.getenv("TRUSTED_PROXIES", "0"))
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    MAX_CONTENT_LENGTH = 64 * 1024  # Tipps und Logins sind viel kleiner

    FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:4200")
