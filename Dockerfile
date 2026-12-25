FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements-cloudrun.txt ./requirements-cloudrun.txt
RUN python -m pip install --upgrade pip \
    && pip install -r requirements-cloudrun.txt

COPY alembic.ini ./alembic.ini
COPY alembic ./alembic
COPY app ./app

# Cloud Run injects PORT. The app must listen on 0.0.0.0.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
