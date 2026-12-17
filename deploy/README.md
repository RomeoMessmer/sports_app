# Demo auf einem Server

Startet die öffentliche Demo mit HTTPS in zwei Containern:

- **web:** Caddy liefert das Frontend aus, leitet `/api` weiter und holt und erneuert das Zertifikat selbst.
- **demo:** das Backend mit `DEMO=1`, eigener Datenbank und stündlichem Zurücksetzen. Von außen nur über Caddy erreichbar.

Ein F1-Account, Schlüssel oder echte Daten sind nicht nötig.

## Voraussetzungen

- Ein Linux-Server (z. B. Ubuntu oder Debian) mit 2 GB RAM. Im Betrieb reichen etwa 200 MB, das Bauen des Frontends braucht mehr.
- [Docker mit Compose](https://docs.docker.com/engine/install/)
- Eine Domain oder Subdomain, deren A-Eintrag auf die IP-Adresse des Servers zeigt. Ein AAAA-Eintrag nur, wenn der Server auch per IPv6 erreichbar ist.
- Die Ports 80 und 443 sind in der Firewall offen. Ohne sie gibt es kein Zertifikat.

## Starten

```bash
git clone https://github.com/RomeoMessmer/sports_app.git
cd sports_app/deploy
cp .env.example .env      # DEMO_DOMAIN eintragen
docker compose up -d --build --wait
```

Die Demo läuft dann unter `https://<DEMO_DOMAIN>` und startet auch nach einem Neustart des Servers wieder.

## Aktualisieren

```bash
git pull
docker compose up -d --build --wait
docker image prune -f     # alte Images löschen
```

## Nachsehen und anhalten

```bash
docker compose ps         # läuft alles?
docker compose logs -f    # Meldungen, Ende mit Strg+C
docker compose down       # anhalten, Daten und Zertifikate bleiben
```

Kommt keine Verbindung zustande, zeigt `docker compose logs web` meistens den Grund: Die Domain zeigt noch nicht auf den Server, oder Port 80 bzw. 443 ist zu.

## Auf dem eigenen Rechner ausprobieren

`DEMO_DOMAIN=localhost` in `.env` eintragen und `https://localhost` öffnen. Der Browser warnt, weil das Zertifikat selbst erstellt ist.

## Die echte App

Diese Einrichtung ist nur für die Demo. Für die echte App kommen noch Backups der Datenbank, Einladungscode und F1-Account dazu.
