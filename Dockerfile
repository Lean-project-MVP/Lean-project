FROM node:24-bookworm-slim AS build
WORKDIR /src
COPY frontend_new/package*.json ./
RUN npm ci
COPY frontend_new/ ./
ENV VITE_USE_MOCKS=false VITE_API_URL=/api
RUN npm run build

FROM caddy:2-alpine AS web
COPY --from=build /src/dist /srv
COPY Caddyfile /etc/caddy/Caddyfile

FROM python:3.11-slim AS api
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ .
RUN mkdir -p /data
ENV LEAN_DATABASE_URL=sqlite:////data/lean_v02.db PYTHONUNBUFFERED=1
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
