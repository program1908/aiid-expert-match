"""Отзывы «Подходит / Не подходит» → results/feedback.csv.

Файл — только журнал отзывов (данные для улучшения поиска на пилоте). На выдачу он не влияет:
скрытие по 👎 живёт в st.session_state текущей сессии браузера (см. legacy/app.py), поэтому после
обновления страницы все эксперты снова видны и репетиции не портят демо.
Путь можно переопределить переменной окружения AIID_FEEDBACK (для тестов).
"""
from __future__ import annotations

import csv
import os
import re
from datetime import datetime
from pathlib import Path

from src.loader import ROOT
from src.textproc import normalize

FIELDS = ["timestamp", "query", "query_key", "expert_id", "expert_name", "verdict", "rank", "match_percent", "base"]


def feedback_path() -> Path:
    return Path(os.environ.get("AIID_FEEDBACK", ROOT / "results" / "feedback.csv"))


def query_key(query: str) -> str:
    """Нормализованный запрос: регистр, «ё», лишние пробелы не важны."""
    return re.sub(r"\s+", " ", normalize(query)).strip()


def record(query: str, expert_id: str, expert_name: str, verdict: str, rank: int = 0,
           match_percent: int = 0, base: str = "demo") -> None:
    path = feedback_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists() or path.stat().st_size == 0
    with path.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow({"timestamp": datetime.now().isoformat(timespec="seconds"), "query": query,
                    "query_key": query_key(query), "expert_id": expert_id, "expert_name": expert_name,
                    "verdict": verdict, "rank": rank, "match_percent": match_percent, "base": base})
