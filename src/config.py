"""Настройки поиска. Веса подобраны на эталонных запросах скриптом src/tune_weights.py."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
MODEL_ID = "minishlab/potion-multilingual-128M"
MODEL_DIR = MODELS_DIR / "potion-multilingual-128M"
MODEL_FILES = ("model.safetensors", "tokenizer.json", "config.json")
EMB_CACHE = MODELS_DIR / "expert_emb.npy"


@dataclass
class SearchConfig:
    # вклад сигналов в релевантность (сумма = 1); без модели семантика выключается.
    # Dev (20 бытовых перефразировок) предпочитает bm25 = 0 (11/20), но тогда на эталонах P@3 падает до 0.76.
    # Выбран компромисс 0.1 / 0.45 / 0.45 (решение пользователя): эталоны 7/7, P@3 0.90; dev 10/20.
    weights: dict[str, float] = field(default_factory=lambda: {"bm25": 0.1, "char": 0.45, "semantic": 0.45})
    weights_no_model: dict[str, float] = field(default_factory=lambda: {"bm25": 0.0, "char": 1.0})

    # множители за занятость: итоговый скор = релевантность × множитель
    availability_factors: dict[str, float] = field(default_factory=lambda: {
        "свободен": 1.0, "частично занят": 0.93, "занят": 0.85})

    # BM25
    bm25_k1: float = 1.5
    bm25_b: float = 0.75
    # вес совпадения через синоним / смежное понятие относительно буквального
    synonym_weight: float = 0.9
    related_weight: float = 0.6
    # отрасль в запросе («акимат», «завод», «банк») — чаще контекст заказчика, чем требование к эксперту:
    # её вес в покрытии умножается на этот коэффициент
    industry_concept_weight: float = 0.25
    # слово запроса вне словаря, которое в профиле встречается только внутри словарной фразы
    # («персональные» в «защите персональных данных»), засчитывается с этим весом
    bound_term_weight: float = 0.25
    # обычное слово запроса вне словаря (часто — описание ситуации, а не требование) относительно понятия
    term_unit_weight: float = 1.0

    # TF-IDF по символьным n-граммам (устойчив к опечаткам)
    char_ngram: tuple[int, int] = (3, 5)

    # эмбеддинги: "doc" — профиль целиком, "chunk" — лучший фрагмент, "mix" — среднее двух
    semantic_mode: str = "mix"
    semantic_expand: bool = True      # добавлять к запросу названия найденных понятий-навыков (помогает KZ/EN);
                                      # отрасли-контекст не добавляются (см. ExpertSearch._semantic_text)

    model_dir: Path = MODEL_DIR
    emb_cache: Path | None = EMB_CACHE


DEFAULT_CONFIG = SearchConfig()
