FROM python:3.12-slim

ARG GIT_COMMIT_SHA=local
LABEL org.opencontainers.image.revision=$GIT_COMMIT_SHA

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GIT_COMMIT_SHA=$GIT_COMMIT_SHA \
    TAXI_DB_PATH=/var/lib/taxi/taxi.sqlite3

WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && groupadd --gid 10001 taxi \
    && useradd --uid 10001 --gid taxi --no-create-home --shell /usr/sbin/nologin taxi \
    && install -d -o taxi -g taxi /var/lib/taxi \
    && install -o taxi -g taxi /dev/null /var/lib/taxi/.keep

COPY app/ app/
COPY resources/regions.json resources/regions.json

USER taxi
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
