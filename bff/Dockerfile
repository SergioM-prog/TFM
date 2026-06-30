# Build context = project root (gcloud builds submit .)
# Multi-stage: 1) compila el frontend con Vite  2) sirve dist/ + proxy con FastAPI

# ── Stage 1: build del frontend ──────────────────────────────────────────────
FROM node:20-slim AS frontend
WORKDIR /fe
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# El front llama a /api (mismo origen, el BFF proxea al backend privado)
ENV VITE_API_BASE_URL=/api
ENV VITE_USE_MOCK=false
RUN npm run build

# ── Stage 2: BFF FastAPI ─────────────────────────────────────────────────────
FROM python:3.11-slim
WORKDIR /app
COPY bff/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY bff/server.py .
COPY --from=frontend /fe/dist ./dist

EXPOSE 8080
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080"]
