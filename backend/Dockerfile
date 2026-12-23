FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HOME=/app/model-cache HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
WORKDIR /app/backend
RUN groupadd --gid 10001 careerpilot && useradd --uid 10001 --gid 10001 --create-home careerpilot && mkdir -p /app/model-cache && chown -R 10001:10001 /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && pip check
COPY --chown=10001:10001 backend/app app
COPY --chown=10001:10001 backend/alembic alembic
COPY --chown=10001:10001 backend/alembic.ini backend/job_boards.example.json ./
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
