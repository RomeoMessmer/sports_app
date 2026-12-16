import hmac

from flask import Blueprint, abort, current_app, jsonify, request
from flask_jwt_extended import create_access_token, current_user, jwt_required
from werkzeug.security import check_password_hash, generate_password_hash

from app.demo import demo_user, is_demo
from app.limiter import current_user_id, limiter, login_email, was_rejected
from app.models import Group, User, db

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

MIN_PASSWORD_LENGTH = 8

# Wird geprüft, wenn es das Konto nicht gibt: Die Antwortzeit verrät dann nicht, welche E-Mails existieren
DUMMY_HASH = generate_password_hash("kein echtes Passwort")


def user_json(u):
    return {"id": u.id, "email": u.email, "username": u.username, "isAdmin": u.is_admin}


def issue_token(user):
    return create_access_token(identity=str(user.id), additional_claims={"ver": user.token_version})


def set_password(user, password):
    """Setzt das Passwort und macht alle bisherigen Logins des Users ungültig."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Das Passwort muss mindestens {MIN_PASSWORD_LENGTH} Zeichen lang sein")
    user.password = generate_password_hash(password)
    user.token_version = (user.token_version or 0) + 1


def json_strings(*fields):
    """Liest Textfelder aus dem Request. Fehlende Felder sind leer, andere Typen ein Fehler."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, description="Ungültige Eingaben")
    values = [data.get(field) or "" for field in fields]
    if not all(isinstance(value, str) for value in values):
        abort(400, description="Ungültige Eingaben")
    return values


@auth_bp.post("/register")
@limiter.limit("10 per hour")
def register():
    email, username, password, invite_code = json_strings("email", "username", "password", "inviteCode")
    email, username = email.strip().lower(), username.strip()

    expected = current_app.config["INVITE_CODE"]
    if not expected:
        abort(403, description="Die Registrierung ist deaktiviert")
    if not hmac.compare_digest(invite_code.strip().encode(), expected.encode()):
        abort(403, description="Der Einladungscode ist falsch")

    if not email or len(username) < 3 or len(password) < MIN_PASSWORD_LENGTH:
        abort(400, description="Ungültige Eingaben")
    if User.query.filter_by(email=email).first():
        abort(409, description="E-Mail bereits registriert")
    if User.query.filter_by(username=username).first():
        abort(409, description="Benutzername bereits vergeben")

    user = User(email=email, username=username,
                password=generate_password_hash(password), championships=0)
    db.session.add(user)

    # Jeder neue User landet automatisch in der globalen Gruppe
    group = Group.query.filter_by(name="Global Group").first()
    if group is not None:
        group.users.append(user)
    db.session.commit()

    return {"token": issue_token(user), "user": user_json(user)}, 201


@auth_bp.post("/login")
@limiter.limit("10 per minute; 50 per hour", deduct_when=was_rejected)
@limiter.limit("20 per hour", key_func=login_email, deduct_when=was_rejected)
def login():
    email, password = json_strings("email", "password")
    user = User.query.filter_by(email=email.strip().lower()).first()

    if not check_password_hash(user.password if user else DUMMY_HASH, password) or user is None:
        abort(401, description="E-Mail oder Passwort falsch")

    return {"token": issue_token(user), "user": user_json(user)}


@auth_bp.post("/demo")
@limiter.limit("60 per hour")
def demo_login():
    """Anmeldung ohne Passwort, nur in der Demo."""
    user = demo_user() if is_demo() else None
    if user is None:
        abort(404, description="Es gibt hier keine Demo")
    return {"token": issue_token(user), "user": user_json(user)}


@auth_bp.post("/change_password")
@limiter.limit("10 per hour", key_func=current_user_id, deduct_when=was_rejected)
@jwt_required()
def change_password():
    current, new = json_strings("currentPassword", "newPassword")
    if not check_password_hash(current_user.password, current):
        abort(403, description="Das aktuelle Passwort ist falsch")
    try:
        set_password(current_user, new)
    except ValueError as error:
        abort(400, description=str(error))
    db.session.commit()
    # Andere Geräte sind jetzt abgemeldet, dieses bekommt ein neues Token
    return {"token": issue_token(current_user)}


@auth_bp.post("/logout")
def logout():
    # Das Token liegt nur im Browser (localStorage) und wird dort gelöscht
    return jsonify(ok=True)


@auth_bp.get("/me")
@jwt_required()
def me():
    return jsonify(user_json(current_user))
