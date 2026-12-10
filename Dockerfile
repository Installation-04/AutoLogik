# ── Stage 1: build the SPA ────────────────────────────────────────────────────
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ── Stage 2: API + static frontend in one process ────────────────────────────
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    AUTOLOGIK_DATABASE_URL=sqlite:////data/autologik.db \
    AUTOLOGIK_SECRET_FILE=/data/.secret
WORKDIR /app
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY backend ./backend
COPY --from=web /web/dist ./frontend/dist
RUN useradd -r -u 10001 autologik && mkdir /data && chown autologik /data
USER autologik
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8000/health')"
# One worker on purpose: the scheduler and run queue live in-process.
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
