# AIID Expert Match — API для Hugging Face Spaces (Docker). Этот файл и README.md кладутся в корень Space.
# Код берётся из публичного репозитория на GitHub при сборке; модель эмбеддингов скачивается один раз туда же.
FROM python:3.14-slim

RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Spaces запускают контейнер от пользователя с UID 1000 — ему нужны права на папку приложения
# (кеш эмбеддингов в models/, журнал отзывов в results/)
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /home/user

ARG REPO=https://github.com/program1908/aiid-expert-match.git
ARG REF=main
# свежий коммит ветки → другой ответ GitHub → слой клонирования не берётся из кеша при «Factory rebuild»
ADD https://api.github.com/repos/program1908/aiid-expert-match/commits/${REF} /tmp/ref.json
RUN git clone --depth 1 --branch "${REF}" "${REPO}" app
WORKDIR /home/user/app

RUN pip install --user -r requirements.txt
# модель (~531 МБ) — один раз при сборке, с докачкой и проверкой sha256; не скачалась — API работает без эмбеддингов
RUN python -m src.download_model || echo "WARNING: model not downloaded, API runs without embeddings"

# во время работы — без обращений в сеть за моделью. ALLOWED_ORIGINS и ANTHROPIC_API_KEY задаются
# в настройках Space (Variables and secrets) и приходят сюда переменными окружения
ENV HF_HUB_OFFLINE=1
EXPOSE 7860
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "7860"]
