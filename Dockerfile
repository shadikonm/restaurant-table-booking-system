FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_ENV=production \
    DATABASE_PATH=/data/restaurant.db LOG_DIR=/data/logs BACKUP_DIR=/data/backups
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home appuser && mkdir -p /data && chown appuser /data
COPY src/ ./src/
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=2)"
CMD ["sh", "-c", "python -c 'import sys; sys.path.insert(0, \"src\"); import app; app.init_db()' && gunicorn --chdir src -w 2 -b 0.0.0.0:8000 app:app"]
