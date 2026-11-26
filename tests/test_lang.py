"""Язык запроса и веса сигналов по языку (src/textproc.detect_lang, src/search.effective_weights).

От языка зависят и обоснования (на каком языке писать), и ранжирование: для KZ/EN char выключается.
Поэтому русский запрос с английскими терминами обязан оставаться русским — иначе он потеряет char-сигнал.
Модель здесь не грузится — тесты быстрые.
"""
import pytest

from src.config import SearchConfig
from src.explain import detect_lang as detect_lang_explain
from src.search import effective_weights
from src.textproc import detect_lang

RU_MIXED = [
    "внедрение SIEM в банке",
    "Python для ML",
    "Нужен эксперт по кибербезопасности банков, желательно с опытом внедрения SIEM",
    "нужен product manager в финтех",
    "DevOps: Kubernetes, CI/CD для банка",
    "Data Scientist (Python, SQL) для ритейла",
    "нужен data engineer with Spark experience для банка",   # английские служебные слова, но есть кириллица
    "Power BI дашборды для отдела продаж",
    "эксперт в Алматы по SIEM",
]
RU_LATIN_ONLY = ["SIEM", "Kafka Spark", "ML engineer, Python, PyTorch"]   # нет английских служебных слов
EN = [
    "Looking for a product manager with fintech experience to launch a mobile banking app",
    "We need a SIEM expert for a bank",
]
KZ = [
    "Мұнай кен орындарын игеру және бұрғылау бойынша тәжірибелі сарапшы керек",
    "SIEM енгізу тәжірибесі бар маман керек",
    "Python бойынша маман керек",
]


@pytest.mark.parametrize("query", RU_MIXED + RU_LATIN_ONLY)
def test_russian_with_english_terms_stays_russian(query):
    assert detect_lang(query) == "ru"


@pytest.mark.parametrize("query", EN)
def test_english(query):
    assert detect_lang(query) == "en"


@pytest.mark.parametrize("query", KZ)
def test_kazakh_even_with_latin_terms(query):
    assert detect_lang(query) == "kz"


def test_explain_reexports_same_function():
    assert detect_lang_explain is detect_lang


def test_weights_russian_unchanged():
    w = SearchConfig().weights
    assert effective_weights(w, "ru", has_model=True) == w


@pytest.mark.parametrize("lang", ["kz", "en"])
def test_weights_non_russian_drop_char_and_keep_proportions(lang):
    w = SearchConfig().weights                                   # 0.1 / 0.45 / 0.45
    e = effective_weights(w, lang, has_model=True)
    assert e["char"] == 0.0
    assert sum(e.values()) == pytest.approx(1.0)
    assert e["semantic"] / e["bm25"] == pytest.approx(w["semantic"] / w["bm25"])
    assert e["bm25"] == pytest.approx(0.1 / 0.55) and e["semantic"] == pytest.approx(0.45 / 0.55)


def test_weights_without_model_keep_char():
    w = SearchConfig().weights_no_model                          # char — единственный смысловой сигнал
    assert effective_weights(w, "kz", has_model=False) == w
    assert effective_weights(w, "en", has_model=False) == w
