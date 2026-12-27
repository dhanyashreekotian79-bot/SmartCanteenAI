# Stage 1: Build React + Vite frontend
FROM node:20-alpine AS frontend-builder

WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
ENV VITE_API_BASE_URL=/api/v1
RUN npm run build

# Stage 2: FastAPI backend serving both API (/api/v1) and built SPA
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000 \
    HOST=0.0.0.0 \
    SEED_ON_START=true

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend ./backend
COPY scripts ./scripts
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

RUN mkdir -p /app/backend/data/uploads

EXPOSE 8000

# Optionally seed idempotently without printing credentials to logs,
# then run a single worker so the singleton APScheduler starts once.
CMD ["sh", "-c", "if [ \"$SEED_ON_START\" = \"true\" ]; then python -c \"import sys; sys.path.insert(0, 'scripts'); import seed_db; print('DB seeded:', seed_db.seed_all())\"; fi && exec uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
