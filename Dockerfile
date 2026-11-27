FROM node:22-bookworm-slim AS manager
WORKDIR /build
COPY manager/package*.json ./
RUN npm ci
COPY manager/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.12.5 /uv /usr/local/bin/uv
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev
COPY backend/alembic.ini ./
COPY backend/app ./app
COPY backend/migrations ./migrations
COPY --from=manager /build/dist ./manager
ENV MANAGER_DIST_DIR=/app/manager
RUN useradd --uid 10001 --no-create-home suyang
USER suyang
EXPOSE 8000
CMD ["sh", "-c", ".venv/bin/alembic upgrade head && exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000"]
