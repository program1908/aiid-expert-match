# AIID Expert Match — офлайн-подбор экспертов (Streamlit)
#   docker build -f legacy/Dockerfile -t aiid-expert-match-legacy .   (из корня проекта)
#   docker run -p 8501:8501 aiid-expert-match-legacy   → http://localhost:8501
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
# Модель: берётся из models/, если она есть в контексте сборки, иначе скачивается один раз при сборке.
# Если скачать не удалось, приложение всё равно работает — без эмбеддингов, в упрощённом режиме.
RUN python -m src.download_model || echo "WARNING: model not downloaded, app runs without embeddings"

# во время работы — никаких обращений в сеть за моделью
ENV HF_HUB_OFFLINE=1
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')" || exit 1
CMD ["python", "-m", "streamlit", "run", "legacy/app.py", "--server.headless", "true", \
     "--server.address", "0.0.0.0", "--server.port", "8501"]
