FROM node:24-bookworm-slim AS frontend-build

WORKDIR /build/frontend
RUN npm install --global pnpm@11.25.0
COPY frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY frontend/ ./
RUN pnpm build

FROM python:3.12-slim AS backend

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend

WORKDIR /app/backend
COPY backend /app/backend
RUN pip install --no-cache-dir .
COPY config /app/config
WORKDIR /app/backend

FROM backend AS application
COPY --from=frontend-build /build/frontend/dist /app/frontend/dist
