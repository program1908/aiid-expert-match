"""Общие фикстуры тестов API.

- Отзывы пишутся во временный файл (AIID_FEEDBACK) — results/feedback.csv не трогается.
- Движок с моделью грузится один раз на всю сессию (~10 с), клиент общий для test_api и test_assistant.
- Реальный Claude API в тестах не вызывается никогда: ключ в окружении пустой, а фабрика клиента
  подменена заглушкой, которая падает при вызове. Тесты Claude-режима подставляют свой фейковый клиент.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

FEEDBACK = Path(tempfile.mkdtemp()) / "feedback.csv"
os.environ["AIID_FEEDBACK"] = str(FEEDBACK)

from fastapi.testclient import TestClient  # noqa: E402

import backend.assistant as assistant  # noqa: E402
from backend.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:        # lifespan: модель и индекс грузятся один раз
        yield c


@pytest.fixture(autouse=True)
def no_real_claude(monkeypatch):
    # пустое значение важнее .env (загрузчик .env не перезаписывает заданные переменные)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")

    def forbidden(cfg):
        raise AssertionError("реальный Claude API в тестах не вызывается")

    monkeypatch.setattr(assistant, "_make_client", forbidden)
