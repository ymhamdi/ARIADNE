# WASSEL CARE backend - FastAPI + Alembic, runtime dependencies only, non-root user.
# Built by docker-compose.yml (context ./backend). The container runs `alembic upgrade head`
# then uvicorn on port 8000 (see the compose `command`).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    STORAGE_DIR=/data/storage

WORKDIR /app

# Optional OCR (image documents): uncomment to install Tesseract with French + English data.
# RUN apt-get update \
#  && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fra tesseract-ocr-eng \
#  && rm -rf /var/lib/apt/lists/*

# Runtime requirements only (no pytest/ruff/pgserver): every package ships manylinux wheels.
COPY requirements.txt ./
RUN pip install -r requirements.txt

# Unprivileged user; only the encrypted document store is writable.
RUN groupadd --system --gid 10001 wassel \
 && useradd --system --uid 10001 --gid wassel --no-create-home --shell /usr/sbin/nologin wassel \
 && mkdir -p /data/storage \
 && chown wassel:wassel /data/storage \
 && chmod 700 /data/storage

# Application code stays owned by root (read-only for the runtime user).
COPY alembic.ini ./
COPY app ./app
COPY migrations ./migrations
COPY scripts ./scripts
COPY demo_data ./demo_data

USER wassel
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=5 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"]

CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
