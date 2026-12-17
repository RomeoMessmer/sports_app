import os
from datetime import timedelta

from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent  # Ordner, in dem diese Datei liegt (app/)
DB_PATH = BASE_DIR / "instance" / "f1_game.db"

DEMO_DB_PATH = BASE_DIR / "instance" / "demo.db"


def settings_for(demo: bool) -> dict:
    """
    Die Demo hat immer eine eigene Datenbank, auch wenn DATABASE_URL gesetzt ist, weil sie
    stündlich gelöscht wird. Mit einem eigenen Schlüssel gelten Demo-Logins nie in der echten App.
    """
    key = os.environ["JWT_SECRET_KEY"]
    if demo:
        return {"database": f"sqlite:///{DEMO_DB_PATH}", "jwt_key": f"demo:{key}"}
    return {"database": os.getenv("DATABASE_URL", f"sqlite:///{DB_PATH}"), "jwt_key": key}


DEMO = os.getenv("DEMO") == "1"
_settings = settings_for(DEMO)


class Config:
    DEMO = DEMO  # öffentliche Demo mit erfundenen Daten, siehe app/demo.py
    SECRET_KEY = os.environ.get("SECRET_KEY", "devkey")
    SQLALCHEMY_DATABASE_URI = _settings["database"]
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_SECRET_KEY = _settings["jwt_key"]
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

    # Angaben für Impressum und Datenschutzerklärung. Nur in .env, damit keine Adresse auf GitHub landet
    LEGAL = {
        "name": os.getenv("LEGAL_NAME", "").strip(),
        "address": [line.strip() for line in os.getenv("LEGAL_ADDRESS", "").split(",") if line.strip()],
        "email": os.getenv("LEGAL_EMAIL", "").strip(),
        "host": os.getenv("LEGAL_HOST", "").strip(),
    }

    FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:4200")
