FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Installs runtime dependencies only; test tools are in
# requirements-dev.txt. Installed before the code is copied so that
# this layer stays cached.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# The file cache for source data lives in /data/cache (a volume with Docker Compose).
RUN useradd --system --no-create-home hub \
    && mkdir -p /data/cache \
    && chown hub /data/cache
USER hub
ENV SEMANTIC_HUB_CACHE_DIR=/data/cache
# Retry the catalog database for up to 60 seconds at start, e.g. while it restarts.
ENV SEMANTIC_HUB_DATABASE_START_TIMEOUT=60

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"]

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
