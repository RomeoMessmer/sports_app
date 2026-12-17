"""Einstellungen für den Server. gunicorn liest diese Datei von selbst."""

bind = "0.0.0.0:5000"
# Ein Prozess: Der stündliche Abruf läuft darin, und die Login-Versuche werden im Speicher gezählt
workers = 1
threads = 8


def post_worker_init(worker):
    from app.app import start_scheduler

    start_scheduler(worker.wsgi, run_now=True)
