FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR=/tmp/matplotlib
WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# Ohne Root-Rechte laufen lassen, schreiben darf die App nur in diese Ordner
RUN useradd --create-home app \
    && mkdir -p app/instance cache \
    && chown app:app app/instance cache
USER app

EXPOSE 5000
HEALTHCHECK --interval=30s --start-period=60s --start-interval=2s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/home/', timeout=5)"
CMD ["sh", "start.sh"]
