# OxyCare BD — app image (see docker-compose.yml for the full stack).
FROM python:3.12-slim

EXPOSE 8000

# Keeps Python from generating .pyc files in the container
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/backend
# Published sites live inside /app so the non-root user can write them.
ENV PUBLISH_DIR=/app/published_sites

WORKDIR /app

# Install pip requirements (real deps live in backend/requirements.txt;
# the old root requirements.txt was a VS Code stub missing most packages)
COPY backend/requirements.txt ./backend/requirements.txt
RUN python -m pip install --no-cache-dir -r backend/requirements.txt gunicorn==21.2.0

COPY . /app

# Creates a non-root user with an explicit UID and adds permission to access the /app folder
RUN adduser -u 5678 --disabled-password --gecos "" appuser \
    && mkdir -p /app/published_sites \
    && chown -R appuser /app
USER appuser

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import json,urllib.request; assert json.load(urllib.request.urlopen('http://127.0.0.1:8000/api/health',timeout=3))['database']=='ok'"

# Real entrypoint (scripts.gen_api_docs:app only regenerates docs at import)
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "-k", "uvicorn.workers.UvicornWorker", "app.main:app"]
