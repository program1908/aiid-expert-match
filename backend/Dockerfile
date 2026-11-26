# AIID Expert Match — REST API (FastAPI + движок поиска). Собирается из корня проекта:
#   docker compose up --build            (вместе с веб-приложением, см. docker-compose.yml)
#   docker build -f backend/Dockerfile -t aiid-api .   и   docker run -p 8000:8000 aiid-api
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

# только то, что нужно API: движок, данные, отчёты метрик и модель (если лежит в models/)
COPY src ./src
COPY backend ./backend
COPY data ./data
COPY results ./results
COPY models ./models
# модели в контексте нет — скачивается один раз при сборке; не скачалась — API работает без эмбеддингов
RUN python -m src.download_model || echo "WARNING: model not downloaded, API runs without embeddings"

# во время работы — без обращений в сеть за моделью; ключ ассистента — только из окружения (env_file), не из образа
ENV HF_HUB_OFFLINE=1
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=60s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')" || exit 1
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
