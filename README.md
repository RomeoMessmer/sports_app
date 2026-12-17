# F1 Tippspiel

[![CI](https://github.com/RomeoMessmer/sports_app/actions/workflows/ci.yml/badge.svg)](https://github.com/RomeoMessmer/sports_app/actions/workflows/ci.yml)

Ein Tippspiel für die Formel 1, mit dem Freunde und Familie in eigenen Gruppen auf jedes Rennwochenende tippen. Die echten Ergebnisse holt das Backend automatisch und wertet alle Tipps aus. Am Saisonende wird zusätzlich jede selbst getippte WM-Tabelle mit der echten WM verglichen.

Das Projekt ist inoffiziell und steht in keiner Verbindung zur Formel 1.

Entstanden ist das Projekt aus unserer Tipprunde, die wir vorher per Chat geführt haben. Die alten Tipps der Saison 2026 sind importiert.

## Screenshots

| Gruppenseite | Tippabgabe |
|---|---|
| ![Gruppenseite mit nächstem Rennen, Tabelle und Tipps](docs/screenshots/gruppe.png) | ![Tippabgabe mit Top 10, Pole und schnellster Runde](docs/screenshots/tippabgabe.png) |
| **Saisonstatistik** | **WM-Vergleich** |
| ![Punkteverlauf der Gruppe als Liniendiagramm](docs/screenshots/statistik.png) | ![Getippte WM-Tabelle neben der echten](docs/screenshots/wm-vergleich.png) |

Die Screenshots zeigen erfundene Testdaten.

## Funktionen

- **Gruppen:** eigene Tipprunden erstellen, optional mit Passwort, und Gruppen beitreten. Jede Gruppe hat ihre eigene Tabelle.
- **Tippabgabe:** Top 10 per Drag & Drop sortieren, Pole und schnellste Runde wählen, Boxenstrategie aus Reifen zusammenstellen. An Sprintwochenenden zusätzlich Sprint-Tipps (Sprint-Pole, Punkte-Chips, Over- und Underperformer).
- **Tippschluss:** Der Renn-Tipp ist ab dem Qualifying gesperrt, der Sprint-Tipp ab dem Sprint-Qualifying. Die Tipps der anderen werden erst nach dem Rennen sichtbar.
- **Automatische Auswertung:** Ein stündlicher Job prüft, ob neue Ergebnisse verfügbar sind, lädt sie über [FastF1](https://github.com/theOehrly/Fast-F1) und berechnet Punkte und Tabellen neu.
- **Admin-Seite:** Admins bewerten unter `/admin` Bold Predictions sowie Over- und Underperformer und tragen den Driver of the Day ein. Danach werden Punkte und Tabellen neu berechnet.
- **Konten:** Registrierung nur mit Einladungscode, Passwort änderbar. Ein Passwortwechsel meldet alle anderen Geräte ab.
- **Tippeinsicht:** pro Rennen die Tipps aller Mitglieder neben dem echten Ergebnis, Treffer markiert.
- **Saisonstatistik:** Punkteverlauf der Gruppe als Liniendiagramm, dazu Bestleistungen und Trefferquoten pro Kategorie, für die Gruppe und jeden Spieler einzeln. Frühere Saisons bleiben auswählbar.
- **Weltweite Rangliste:** alle Spieler aller Gruppen nach Punkten. Wer in mehreren Gruppen tippt, steht mehrfach drin.
- **WM-Vergleich:** Aus den Tipps jedes Spielers entsteht eine eigene Fahrer-WM, die mit der echten verglichen wird. Nach dem letzten Rennen kommt der Bonus daraus automatisch in die Gruppentabelle.

## Tech-Stack

| Bereich | Technologien |
|---|---|
| Frontend | Angular 21 (Standalone Components, Signals, `rxResource`), Angular CDK (Drag & Drop), SCSS |
| Backend | Python, Flask (Blueprints), Flask-JWT-Extended, SQLAlchemy, Flask-Migrate/Alembic |
| Daten | SQLite, FastF1 (Rennergebnisse) |
| Automatisierung | APScheduler bzw. Cron, Flask-CLI-Befehle |

## Architektur

```
Angular-Frontend ──HTTP/JSON──▶ Flask-API ──▶ SQLAlchemy ──▶ SQLite
   (JWT im Header)                  │
                                    └── stündlicher Job ──▶ FastF1 ──▶ Auswertung
```

- **Authentifizierung:** Login liefert ein JWT, das ein HTTP-Interceptor bei jeder Anfrage mitschickt. Das Backend bestimmt den Nutzer immer aus dem Token, nie aus dem Request-Body.
- **Berechtigungen im Backend:** Tippschluss und Gruppenmitgliedschaft prüft der Server, nicht nur das Frontend.
- **Begrenzte Versuche:** Fehlgeschlagene Logins, Einladungscodes und Gruppenpasswörter sind pro IP-Adresse bzw. Konto begrenzt (Flask-Limiter).
- **Ein Datenformat:** Das Frontend arbeitet mit Fahrerkürzeln (`VER`) und Reifenbuchstaben (`M`). Gespeichert und ausgewertet wird mit Startnummern und Reifennamen, genau wie FastF1 die Ergebnisse liefert. Umgerechnet wird nur an der API-Grenze.
- **Idempotente Auswertung:** Punkte und Tabellen werden bei jeder Auswertung komplett aus den gespeicherten Tipps neu berechnet statt aufaddiert. Dadurch kann man nach Korrekturen oder Importen beliebig oft neu auswerten, ohne dass Punkte doppelt zählen.

## Projektstruktur

```
backend/
  app/
    app.py            # create_app(): Konfiguration, Blueprints, CLI, Scheduler
    models.py         # Datenmodell (SQLAlchemy)
    auth/             # Registrierung, Login (JWT)
    route_config/     # API-Endpoints für Startseite, Gruppen, Tipps und Admin
    scoring.py        # Punkteauswertung
    seasons.py        # Saisonwechsel und Fahrerfeld
    season_stats.py   # Saisonstatistik einer Gruppe
    results.py        # Ergebnisabruf über FastF1
    cli.py            # CLI-Befehle
    seed.py           # Testdaten
    load_data.py      # Import der alten Tipps aus dem Chat
    migrations/       # Alembic-Migrationen
  tests/              # pytest: Punkteauswertung, Statistik, Tippabgabe, Konten und Admin-API
deploy/               # Demo auf einem Server: Docker Compose und Caddy
frontend/
  src/app/
    core/             # Header
    services/         # API-Services, Auth-Interceptor
    pages/            # Startseite, Gruppen, Tippabgabe, WM-Vergleich, …
    shared/, widgets/ # wiederverwendbare Komponenten
```

## Lokal starten

### Voraussetzungen

- Python 3.11+
- Node.js und die Angular CLI
- für den Ergebnisabruf: ein F1-Account mit F1 TV Access (seit Oktober 2026 nötig, siehe unten)

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # Werte eintragen, siehe Tabelle unten
flask --app app.app db upgrade   # Datenbank anlegen
python -m app.seed               # optional: Testdaten (Login: test@example.com / test1234)
python -m app.app                # API auf http://127.0.0.1:5000
```

`python -m app.app` legt beim ersten Start die Saison an, wertet fällige Rennen aus und startet den stündlichen Abruf.

**Saisonwechsel:** Nach dem letzten Rennen bleibt der Endstand sichtbar. 30 Tage vor dem ersten Rennen der neuen Saison legt der stündliche Abruf sie an, übernimmt das Fahrerfeld und setzt die Gruppentabellen zurück. Startnummern, Teams und neue Fahrer werden nach dem ersten Training abgeglichen.

### Frontend

```bash
cd frontend
npm install
npm start
```

Die App läuft dann unter http://localhost:4200. Anfragen an `/api` leitet der Dev-Server über `proxy.conf.json` ans Backend weiter.

### Umgebungsvariablen

| Variable | Zweck |
|---|---|
| `SECRET_KEY` | Flask-Signaturschlüssel |
| `JWT_SECRET_KEY` | Schlüssel zum Signieren der Login-Tokens |
| `INVITE_CODE` | Einladungscode für die Registrierung. Leer = Registrierung geschlossen |
| `F1_USERNAME`, `F1_PASSWORD` | F1-Account für den Ergebnisabruf über FastF1 |
| `FRONTEND_ORIGIN` | optional, erlaubter CORS-Origin (Standard `http://localhost:4200`) |
| `DATABASE_URL` | optional, andere Datenbank als `app/instance/f1_game.db` |
| `DEMO` | optional, `1` startet die öffentliche Demo mit erfundenen Daten, siehe unten |
| `LEGAL_NAME`, `LEGAL_ADDRESS`, `LEGAL_EMAIL`, `LEGAL_HOST` | Betreiber und Hosting-Anbieter für Impressum und Datenschutzerklärung. Nötig, sobald die App öffentlich ist |
| `TRUSTED_PROXIES` | optional, Anzahl der Reverse Proxys vor der App (Standard 0), siehe unten |
| `RATELIMIT_STORAGE_URI` | optional, gemeinsamer Speicher für die Begrenzung bei mehreren Prozessen |
| `FLASK_DEBUG` | optional, `1` aktiviert den Debug-Modus. Nie auf dem Server |

Schlüssel erzeugen: `python -c "import secrets; print(secrets.token_hex(32))"`

## Auf einem Server

- `python -m app.app` ist nur für die Entwicklung. Auf dem Server einen WSGI-Server (z. B. gunicorn) hinter einem Reverse Proxy mit HTTPS verwenden. Der Proxy muss wie der Dev-Server das `/api` aus dem Pfad entfernen.
- `TRUSTED_PROXIES=1` setzen. Sonst sehen alle Anfragen aus, als kämen sie vom Proxy, und falsche Logins einer Person sperren alle. Ohne Proxy muss der Wert 0 bleiben.
- Mit **einem** Prozess starten (mehrere Threads sind in Ordnung) oder `RATELIMIT_STORAGE_URI` setzen, sonst zählt jeder Prozess für sich.
- Bei jedem Deployment `flask --app app.app db upgrade` ausführen und `update-results` stündlich per Cron starten. Beides passiert nur bei `python -m app.app` automatisch.
- `app.seed` nie auf dem Server ausführen: Es löscht alle Daten und legt Konten mit bekanntem Passwort an.

## Öffentliche Demo

Mit `DEMO=1` startet die App als Demo: Auf der Login-Seite gibt es statt des Formulars einen Knopf, und Besucher spielen ohne Passwort als Paul in erfundenen Gruppen.

```bash
cd backend
DEMO=1 python -m app.app
```

- Die Demo nutzt immer `app/instance/demo.db`, auch wenn `DATABASE_URL` gesetzt ist, und eigene Login-Tokens. Echte Gruppen und Konten sind nicht erreichbar.
- Besucher können nur Tipps abgeben. Passwort ändern, Gruppen erstellen und beitreten ist gesperrt, freie Texte werden nicht gespeichert.
- Beim Start und danach stündlich (`update-results`) wird alles zurückgesetzt.
- Für einen Server gibt es eine fertige Einrichtung mit Docker und HTTPS: [deploy/README.md](deploy/README.md)

## CLI-Befehle

```bash
flask --app app.app update-results   # fällige Rennen auswerten, neue Saison starten
flask --app app.app reload-results 2026 20 21  # Ergebnisse neu laden, ohne Runden alle
flask --app app.app rescore 2026     # alle Rennen einer Saison neu auswerten
flask --app app.app make-admin NAME  # Nutzer zum Admin machen
flask --app app.app set-password NAME  # Passwort neu setzen (wird abgefragt)
flask --app app.app judge ID FELD true  # manuell bewertete Tipps, z. B. bold_prediction
```

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest
```

Die Tests decken die Punkteregeln, die Admin-Bewertung und die Tippabgabe ab (Umrechnung der Formate, Tippschluss, Gruppenmitgliedschaft, Validierung). GitHub Actions führt sie bei jedem Push aus und baut das Frontend.

## Punkteregeln

| Tipp | Punkte |
|---|---|
| Sieger richtig | 25 |
| Top 10 exakt richtig | 1000 |
| Alle 10 Fahrer der Top 10 richtig, Reihenfolge falsch | 100 |
| mindestens 8 bzw. 6 Fahrer der Top 10 getippt | 8 bzw. 6 |
| Podium exakt richtig | 18 |
| Podium-Fahrer richtig, Reihenfolge falsch | 15 |
| Pole Position | 12 |
| Schnellste Runde | 10 |
| Bold Prediction (wird manuell bewertet) | 4 |
| Boxenstrategie wurde gefahren | 2 |
| Driver of the Day | 1 |
| **Sprint:** Sprint-Pole | 8 |
| **Sprint:** Punkte-Chip (Fahrer auf exakt getippter Position) | Wert des Chips (1–5) |
| **Sprint:** Over- / Underperformer | 7 / 6 |
| **Saisonende:** Fahrer auf gleichem Platz wie in der echten WM und Punkte im ±10 %-Fenster | 10 pro Fahrer |

## Herausforderungen und Erkenntnisse

- **Datenquelle wurde gesperrt:** Im Oktober 2026 hat F1 das Live-Timing-Archiv, aus dem FastF1 die Daten bezieht, hinter eine Anmeldung gelegt. Seit FastF1 3.9 läuft der Abruf mit F1-Account. Fehlen einzelne Daten (etwa Rundenzeiten), wertet die App alles Übrige trotzdem aus und markiert die Lücken zum Nachtragen.
- **Änderungen an JSON-Spalten:** SQLAlchemy erkennt Änderungen an JSON-Werten nur, wenn ein neues Objekt zugewiesen wird, nicht bei In-Place-Änderungen.
- **Migrationen mit SQLite:** Unbenannte Constraints lassen sich nicht löschen. Gelöst über eine Naming Convention in den SQLAlchemy-Metadaten.

## Ausblick

- Deployment mit HTTPS auf einem eigenen Server
- Tests für das Frontend
- Admin-Oberfläche für Ergebniskorrekturen
- Konto selbst löschen
