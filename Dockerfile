# syntax=docker/dockerfile:1
# TravelerAPI: багатоетапна збірка образу (Python 3.12 / FastAPI / uvicorn)

# ---- Етап 1: builder - встановлюємо залежності в окреме віртуальне оточення ----
FROM python:3.12-slim AS builder
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install -r requirements.txt

# ---- Етап 2: runtime - мінімальний образ лише з venv і кодом застосунку ----
FROM python:3.12-slim AS runtime
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=4567 \
    WEB_CONCURRENCY=4

# окремий непривілейований користувач (процес не запускається від root)
RUN groupadd --system --gid 1000 app \
 && useradd --system --uid 1000 --gid app --no-create-home app

WORKDIR /srv
COPY --from=builder /opt/venv /opt/venv
COPY --chown=app:app app ./app
COPY --chown=app:app db ./db

USER app
EXPOSE 4567

# у slim-образі немає curl/wget, тому healthcheck робимо стандартною бібліотекою Python
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:4567/health', timeout=4).status == 200 else 1)"]

# кількість воркерів uvicorn береться зі змінної WEB_CONCURRENCY
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers ${WEB_CONCURRENCY} --no-access-log"]
