import pytest

from app.app import create_app
from app.auth.auth import set_password
from app.database import db
from app.models import User
from conftest import auth

NEW_USER = {"email": "neu@example.com", "username": "neu", "password": "sicher-genug", "inviteCode": "boxbox"}


def login(client, password="test1234", email="member@example.com", **kwargs):
    return client.post("/auth/login", json={"email": email, "password": password}, **kwargs)


def bearer(response):
    return {"Authorization": f"Bearer {response.get_json()['token']}"}


def test_registration_needs_the_invite_code(client, data):
    for code in (None, "", "falsch"):
        assert client.post("/auth/register", json={**NEW_USER, "inviteCode": code}).status_code == 403
    assert client.post("/auth/register", json=NEW_USER).status_code == 201


def test_registration_is_closed_without_configured_code(app, client, data):
    app.config["INVITE_CODE"] = ""
    assert client.post("/auth/register", json={**NEW_USER, "inviteCode": ""}).status_code == 403


def test_invite_code_cannot_be_guessed_endlessly(client, data):
    codes = [client.post("/auth/register", json={**NEW_USER, "inviteCode": str(i)}).status_code for i in range(11)]
    assert codes == [403] * 10 + [429]


@pytest.mark.parametrize("body", [[], {"email": 1, "password": "x"}, {"email": "a", "password": ["x"]}])
def test_malformed_login_is_a_client_error(client, data, body):
    assert client.post("/auth/login", json=body).status_code == 400


def test_failed_logins_are_limited_per_ip(client, data):
    assert [login(client, "falsch").status_code for _ in range(11)] == [401] * 10 + [429]
    assert "Zu viele Versuche" in login(client).get_json()["message"]
    # andere IP-Adresse
    assert login(client, environ_base={"REMOTE_ADDR": "10.0.0.2"}).status_code == 200


def test_failed_logins_are_limited_per_account_across_ips(client, data):
    codes = [login(client, "falsch", environ_base={"REMOTE_ADDR": f"10.0.0.{i}"}).status_code for i in range(21)]
    assert codes == [401] * 20 + [429]


def test_successful_logins_do_not_count(client, data):
    assert {login(client).status_code for _ in range(15)} == {200}


def test_forwarded_ip_is_only_trusted_behind_a_proxy(client, data, monkeypatch):
    def attempts(test_client):
        return [login(test_client, "falsch", email=f"{i}@example.com",
                      headers={"X-Forwarded-For": f"10.0.0.{i}"}).status_code for i in range(11)]

    assert attempts(client)[-1] == 429  # gefälschter Header hilft nicht

    monkeypatch.setattr("app.config.Config.TRUSTED_PROXIES", 1)
    proxied = create_app()
    with proxied.app_context():
        db.create_all()
        assert attempts(proxied.test_client())[-1] == 401
        db.session.remove()


def test_change_password_logs_out_other_sessions(client, data):
    old = bearer(login(client))
    body = {"currentPassword": "test1234", "newPassword": "viel-besser"}
    response = client.post("/auth/change_password", json=body, headers=old)
    assert response.status_code == 200

    assert client.get("/auth/me", headers=old).status_code == 401
    assert client.get("/auth/me", headers=bearer(response)).status_code == 200
    assert login(client).status_code == 401
    assert login(client, "viel-besser").status_code == 200


def test_old_token_is_rejected_by_group_endpoints(client, data):
    old = auth(data["member"])
    assert client.get("/groups/get_users_groups", headers=old).status_code == 200
    set_password(data["member"], "viel-besser")
    db.session.commit()
    assert client.get("/groups/get_users_groups", headers=old).status_code == 401


def test_change_password_checks_current_and_length(client, data):
    headers = auth(data["member"])
    wrong = {"currentPassword": "falsch", "newPassword": "viel-besser"}
    short = {"currentPassword": "test1234", "newPassword": "kurz"}
    assert client.post("/auth/change_password", json=wrong, headers=headers).status_code == 403
    assert client.post("/auth/change_password", json=short, headers=headers).status_code == 400
    assert client.post("/auth/change_password", json=wrong).status_code == 401
    assert login(client).status_code == 200


def test_set_password_command(app, client, data):
    result = app.test_cli_runner().invoke(args=["set-password", "member"], input="viel-besser\nviel-besser\n")
    assert result.exit_code == 0, result.output
    assert "viel-besser" not in result.output
    assert login(client, "viel-besser").status_code == 200
    assert app.test_cli_runner().invoke(args=["set-password", "member", "--password", "kurz"]).exit_code != 0


def test_group_passwords_cannot_be_guessed_endlessly(client, data):
    from werkzeug.security import generate_password_hash
    data["group"].password = generate_password_hash("geheim")
    db.session.commit()
    headers = auth(data["outsider"])
    codes = [client.post("/groups/join_group", json={"groupId": data["group"].id, "password": str(i)},
                         headers=headers).status_code for i in range(11)]
    assert codes == [403] * 10 + [429]
    assert User.query.filter_by(username="outsider").one().groups == []


def test_join_group_with_password(client, data):
    from werkzeug.security import generate_password_hash
    data["group"].password = generate_password_hash("geheim")
    db.session.commit()
    headers = auth(data["outsider"])
    listed = client.get("/groups/all_groups", headers=headers).get_json()["groups"][0]
    assert listed["password"] is True  # danach entscheidet das Frontend, ob es nach dem Passwort fragt
    wrong = client.post("/groups/join_group", json={"groupId": data["group"].id, "password": ""}, headers=headers)
    assert (wrong.status_code, wrong.get_json()["message"]) == (403, "Das Gruppenpasswort ist falsch")
    right = client.post("/groups/join_group", json={"groupId": data["group"].id, "password": "geheim"}, headers=headers)
    assert right.status_code == 201
