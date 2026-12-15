FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY backend/alembic.ini ./alembic.ini
COPY backend/alembic ./alembic
COPY frontend ./frontend
# published_sites is a mounted volume in production (see docker-compose.yml)
RUN mkdir -p published_sites && useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
# Bare `docker run` has no compose env: without this the default
# ../published_sites resolves to /published_sites (unwritable for appuser).
ENV PUBLISH_DIR=/app/published_sites
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
