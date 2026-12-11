FROM node:24.21.0-bookworm-slim AS frontend-build

WORKDIR /app/frontend

COPY frontend/package.json frontend/package-lock.json frontend/.npmrc ./
RUN npm ci

COPY frontend/index.html frontend/tsconfig.json frontend/vite.config.ts ./
COPY frontend/src ./src
COPY frontend/tests ./tests
COPY frontend/public ./public

ARG VITE_API_BASE_URL
RUN test -n "$VITE_API_BASE_URL" && \
    VITE_API_BASE_URL="$VITE_API_BASE_URL" npm run build

FROM python:3.13-slim

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/REST_API ./backend/REST_API
COPY --from=frontend-build /app/frontend/dist ./frontend/dist

CMD ["sh", "-c", "exec python -m uvicorn backend.REST_API.main:app --host 0.0.0.0 --port \"${PORT:-8000}\""]