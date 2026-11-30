FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend

WORKDIR /app/backend
COPY backend /app/backend
RUN pip install --no-cache-dir .
COPY config /app/config
WORKDIR /app/backend
