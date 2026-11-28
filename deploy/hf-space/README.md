---
title: AIID Expert Match API
emoji: 🔎
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
license: mit
short_description: Expert search API — hybrid BM25 + model2vec, offline
---

# AIID Expert Match — API

REST API проекта [AIID Expert Match](https://github.com/program1908/aiid-expert-match): поиск экспертов по описанию
задачи на русском, казахском и английском с процентом совпадения и обоснованием по фактам профиля.
Данные синтетические, поиск работает без платных API.

- Документация API — `/docs`, проверка работы — `/api/health`.
- Сборка (`Dockerfile`) клонирует публичный репозиторий на GitHub, ставит зависимости и один раз скачивает модель
  эмбеддингов `minishlab/potion-multilingual-128M`.
- Переменные Space: `ALLOWED_ORIGINS` — адрес сайта на Vercel (через запятую, если адресов несколько);
  секрет `ANTHROPIC_API_KEY` — необязательно, без него AI-ассистент работает в офлайн-режиме.

Пошаговая инструкция — [docs/DEPLOY.md](https://github.com/program1908/aiid-expert-match/blob/main/docs/DEPLOY.md).
