FROM node:22-slim AS frontend
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim

WORKDIR /srv/backend

# System deps are not required for the pinned wheel set; keep image slim.
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ml/data /srv/ml/data
COPY backend/app app
COPY --from=frontend /web/dist static

EXPOSE 8000
# Seeding is safe to repeat. Hosts such as Render pass the port in $PORT.
CMD ["sh", "-c", "python -m app.database.seed && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]