import json

from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.database import db
from app.model_creation import create_new_group
from app.models import User, Group, Driver, Season, DriverNumber
from app.route_config.home import current_season

group_bp = Blueprint("group", __name__, url_prefix="/groups")

@group_bp.get("/<int:group_id>")
@jwt_required(optional=True)
def get_group_data(group_id: int):
    group = Group.query.filter_by(id=group_id).first()

    identity = get_jwt_identity()
    user_to_check = db.session.get(User, int(identity)) if identity else None

    if user_to_check not in group.users:
        return {"message": "User is not part of this group"}, 401

    return {
        "id": group.id,
        "name": group.name,
        "standings": json.loads(group.standings) if group.standings else [],
        "user_standings": json.loads(group.user_standings) if group.user_standings else [],
        "users": [
            {
                "username": group_user.username,
                "id": group_user.id,
            }
            for group_user in group.users
        ]
    }, 200

@group_bp.get("/all_groups")
@jwt_required()
def get_all_groups():
    existing_groups = Group.query.all()
    groups = [
        {
            "id": g.id,
            "name": g.name,
            "password": True if g.password else False,
            "members": len(g.users)
        }
        for g in existing_groups
    ]
    return {"groups": groups}, 200

@group_bp.post("/new_group")
@jwt_required()
def create_group():
    data = request.get_json() or {}
    name = (data.get("name") or "").strip().lower()
    password = (data.get("password") or "").strip().lower()
    group = create_new_group(name=name, password=password)
    if group is None:
        return {"message": "Name already taken"}, 400
    return {
        "id": group.id,
        "name": group.name,
        "standings": group.standings,
        "user_standings": group.user_standings,
        "users": [
            {
                "username": group_user.username,
                "id": group_user.id,
            }
            for group_user in group.users
        ]
    }, 201

@group_bp.get('/get_users_groups')
@jwt_required()
def get_users_groups():
    identity = get_jwt_identity()
    user = db.session.get(User, int(identity)) if identity else None
    groups = [
        {
            "id": g.id,
            "name": g.name,
            "members": len(g.users)
        }
        for g in user.groups
    ]
    return {"groups": groups}

@group_bp.get('/get_drivers')
@jwt_required()
def get_drivers():
    season = current_season()
    drivers = [
        {
            "id": d.id,
            "name": d.name,
            "number": dn.number,
            "headshot_url": d.headshot_url,
            "code": d.code,
            "team": dn.team.name if dn.team else None,
        }
        for d, dn in drivers_of_season(season)
    ]
    return {"drivers": drivers}

def drivers_of_season(season: Season):
    return (
        db.session.query(Driver, DriverNumber)
        .join(DriverNumber, DriverNumber.driver_id == Driver.id)
        .filter(DriverNumber.season_id == season.id)
        .options(db.joinedload(DriverNumber.team))
        .order_by(Driver.name)
        .all()
    )