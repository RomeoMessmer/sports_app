from flask import Blueprint, jsonify, request
from flask_jwt_extended import (
    create_access_token, set_access_cookies, unset_jwt_cookies,
    jwt_required, current_user,
)
from werkzeug.security import generate_password_hash, check_password_hash
from app.models import User, db, Group

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

def user_json(u):
    return {"id": u.id, "email": u.email, "name": u.username}

@auth_bp.post("/register")
def register():
    data = request.get_json() or {}
    email = (data.get("email") or "").strip().lower()
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not email or len(username) < 3 or len(password) < 8:
        return jsonify(error="Ungültige Eingaben"), 400
    if User.query.filter_by(email=email).first():
        return jsonify(error="E-Mail bereits registriert"), 409

    user = User(email=email, username=username,
                password=generate_password_hash(password), championships=0)
    db.session.add(user)
    db.session.commit()

    group = Group.query.filter_by(name="Global Group").first()
    group.users.append(user)
    db.session.commit()

    token = create_access_token(identity=str(user.id))
    set_access_cookies(jsonify(user_json(user)), token)
    return {"token": token, "user": user_json(user)}, 201

@auth_bp.post("/login")
def login():
    data = request.get_json() or {}
    email = (data.get("email") or "").strip().lower()
    user = User.query.filter_by(email=email).first()

    if not user or not check_password_hash(user.password, data.get("password") or ""):
        return jsonify(error="E-Mail oder Passwort falsch"), 401

    token = create_access_token(identity=str(user.id))
    set_access_cookies(jsonify(user_json(user)), token)
    return { "token": token, "user": user_json(user) }

@auth_bp.post("/logout")
def logout():
    response = jsonify(ok=True)
    unset_jwt_cookies(response)
    return response

@auth_bp.get("/me")
@jwt_required()
def me():
    return jsonify(user_json(current_user))