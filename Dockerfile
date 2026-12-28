# Stage 1: Build Vite UI
FROM node:22-slim AS ui-build
WORKDIR /ui
COPY ui/package*.json ./
RUN npm ci
COPY ui/ ./
RUN npm run build

# Stage 2: Lightweight Python runtime
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TELO_DATA_DIR=/data \
    TELO_PORT=8000

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir \
    telethon>=1.36.0 \
    requests>=2.31.0 \
    python-dotenv>=1.0.0 \
    rapidfuzz>=3.0.0

COPY paths.py database.py similarity.py monitor.py backup.py updater.py server.py ./
COPY --from=ui-build /ui/dist ./ui/dist

VOLUME ["/data"]
EXPOSE 8000

CMD ["python", "server.py"]
