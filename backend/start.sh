#!/bin/sh
# Startet die App im Container: Schlüssel, Datenbank, Server
set -e

# Beim ersten Start erzeugen und neben der Datenbank ablegen, damit Logins einen Neustart überstehen
KEY_FILE=app/instance/jwt_key
if [ -z "$JWT_SECRET_KEY" ]; then
    if [ ! -s "$KEY_FILE" ]; then
        (umask 077; python -c "import secrets; print(secrets.token_hex(32))" > "$KEY_FILE")
    fi
    JWT_SECRET_KEY=$(cat "$KEY_FILE")
    export JWT_SECRET_KEY
fi
if [ -z "$SECRET_KEY" ]; then
    SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
    export SECRET_KEY
fi

flask --app app.app db upgrade
exec gunicorn "app.app:create_app()"
