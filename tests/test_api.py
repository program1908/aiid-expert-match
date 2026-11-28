"""Тесты REST API (backend/main.py): pytest + TestClient (httpx).

Запуск:  .venv\\Scripts\\python.exe -m pytest
Клиент и движок — общие на сессию (tests/conftest.py, ~10 с на загрузку). Отзывы пишутся во временный файл
(AIID_FEEDBACK), results/feedback.csv не трогается.
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
from pathlib import Path

import pytest

from backend.main import state
from src.loader import EXPERTS_CSV, ROOT

FEEDBACK = Path(os.environ["AIID_FEEDBACK"])        # временный файл из conftest.py

Q_SIEM = "Нужен эксперт по кибербезопасности банков, желательно с опытом внедрения SIEM"
Q_KZ = "Мұнай кен орындарын игеру және бұрғылау бойынша тәжірибелі сарапшы керек"
Q_EN = "Looking for a product manager with fintech experience to launch a mobile banking app"
Q_TYPO = "специалст по машиному обучению для прогнозированя спроса в ритейле"
Q_NONSENSE = "квантовая гравитация в балете"


def search(client, query, **kw):
    r = client.post("/api/search", json={"query": query, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def csv_bytes(n: int) -> bytes:
    """Первые n строк демо-базы как отдельный CSV."""
    rows = list(csv.reader(io.StringIO(EXPERTS_CSV.read_text(encoding="utf-8"))))
    buf = io.StringIO()
    csv.writer(buf).writerows(rows[: n + 1])
    return buf.getvalue().encode("utf-8")


# ---------------------------------------------------------------------- health
def test_health(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["experts"] == 130 and h["synthetic_data"] is True
    assert h["semantic"] is (h["model"] is not None)
    assert h["bases"][0]["id"] == "demo"


# ---------------------------------------------------------------------- поиск
def test_search_siem(client):
    d = search(client, Q_SIEM)
    assert d["status"] == "ok" and len(d["results"]) == 3 and d["elapsed_ms"] > 0
    assert d["understood"]["lang"] == "ru" and d["understood"]["concepts"]
    for i, h in enumerate(d["results"], 1):
        assert h["rank"] == i and 0 <= h["match_percent"] <= 100
        assert len(h["reasons"]) == 3 and all(isinstance(x, str) and x for x in h["reasons"])
        assert h["expert"]["initials"] and re.fullmatch(r"#[0-9A-F]{6}", h["expert"]["avatar_color"])
    assert any(m["skill"] == "SIEM" for h in d["results"] for m in h["matched_skills"])
    scores = [h["score"] for h in d["results"]]
    assert scores == sorted(scores, reverse=True)


def test_search_same_ranking_as_engine(client):
    """API не меняет ранжирование: те же эксперты и проценты, что у ExpertSearch напрямую."""
    engine = state.bases["demo"].engine
    for q in (Q_SIEM, Q_KZ, Q_EN, Q_TYPO):
        direct = engine.search(q, k=5)
        api = search(client, q, k=5)["results"]
        assert [h["expert"]["id"] for h in api] == [r.id for r in direct]
        assert [h["match_percent"] for h in api] == [r.match_percent for r in direct]


def test_search_reference_queries_hit(client):
    """Эталоны: релевантный эксперт в топ-3 — столько же, сколько в results/metrics.json для этого режима:
    с моделью — гибрид (7/7), без модели (AIID_NO_MODEL=1, CI) — «гибрид без модели» (6/7)."""
    metrics = json.loads((ROOT / "results" / "metrics.json").read_text(encoding="utf-8"))
    variant = "hybrid" if state.model is not None else "hybrid_no_model"
    expected = metrics["sets"]["reference"]["variants"][variant]["passed"]
    missed = []
    with (ROOT / "data" / "reference_queries.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        ids = [h["expert"]["id"] for h in search(client, row["query"])["results"]]
        if not set(ids) & set(row["relevant_ids"].split(";")):
            missed.append(row["query_id"])
    assert len(rows) - len(missed) >= expected, (variant, missed)


def test_search_kazakh(client):
    d = search(client, Q_KZ)
    assert d["status"] == "ok" and d["understood"]["lang"] == "kz" and len(d["results"]) == 3
    text = " ".join(d["results"][0]["reasons"])
    assert "Саласы" in text or "саласы" in text
    assert any(h["expert"]["industry"] == "Нефть и газ" for h in d["results"])


def test_search_kazakh_ignores_char_noise(client):
    """KZ-запрос: char выключен. Горный инженер E093 (0/2 требований, казахский текст в био случайно совпадал
    по n-граммам «кен», «орынд») больше не попадает в топ-3; релевантная E102 (2/2, нефть и газ) — в топ-3."""
    engine = state.bases["demo"].engine
    if not engine.has_model:
        pytest.skip("без модели char — единственный смысловой сигнал и для KZ не выключается")
    assert engine.weights_for("kz")["char"] == 0.0 and engine.weights_for("ru") == engine.cfg.weights
    ids = [h["expert"]["id"] for h in search(client, Q_KZ)["results"]]
    assert "E093" not in ids and "E102" in ids


def test_search_english(client):
    d = search(client, Q_EN)
    assert d["understood"]["lang"] == "en" and "ndustry" in " ".join(d["results"][0]["reasons"])


def test_search_typos_understood(client):
    d = search(client, Q_TYPO)
    fixes = {(c["from"], c["to"]) for c in d["understood"]["corrections"]}
    assert ("машиному", "машинному") in fixes
    assert {"машинное обучение", "прогнозирование спроса"} <= set(d["understood"]["concepts"])
    # требование запроса связано с понятием словаря: «прогнозированя спроса» → «прогнозирование спроса»
    reqs = {r["label"]: r for r in d["understood"]["requirements"]}
    assert reqs["прогнозированя спроса"]["concepts"] == ["прогнозирование спроса"]
    assert all(r["concepts"] for r in reqs.values() if r["kind"] == "concept")
    assert all(not r["concepts"] for r in reqs.values() if r["kind"] == "term")


def test_search_nonsense(client):
    d = search(client, Q_NONSENSE)
    assert d["status"] == "no_strong_match" and d["results"][0]["match_percent"] < 30


def test_search_no_words(client):
    d = search(client, "???")
    assert d["status"] == "no_words" and d["results"] == []


def test_search_options(client):
    assert len(search(client, Q_SIEM, k=5)["results"]) == 5
    d = search(client, Q_SIEM, industry="Телеком и ИТ")
    assert d["results"] and all(h["expert"]["industry"] == "Телеком и ИТ" for h in d["results"])
    assert search(client, Q_SIEM, industry="Нет такой отрасли")["status"] == "no_results"
    free = search(client, Q_SIEM, use_availability=False)["results"]
    assert all(h["availability_factor"] == 1.0 for h in free)
    top = search(client, Q_SIEM)["results"]
    nxt = search(client, Q_SIEM, exclude=[top[0]["expert"]["id"]])["results"]
    assert top[0]["expert"]["id"] not in [h["expert"]["id"] for h in nxt] and len(nxt) == 3
    en = search(client, Q_SIEM, lang="en")          # язык обоснований можно задать явно
    assert en["understood"]["lang"] == "en" and en["results"][0]["reasons"][-1].startswith("Industry")


def test_search_validation(client):
    assert client.post("/api/search", json={"query": ""}).status_code == 422
    assert client.post("/api/search", json={"query": "SIEM", "k": 0}).status_code == 422
    assert client.post("/api/search", json={"query": "SIEM", "base": "csv-nope"}).status_code == 404


# ---------------------------------------------------------------------- каталог и профиль
def test_experts_list(client):
    d = client.get("/api/experts").json()
    assert d["total"] == 130 and len(d["items"]) == 12 and d["pages"] == 11 and len(d["industries"]) == 13
    last = client.get("/api/experts", params={"page": 11}).json()
    assert len(last["items"]) == 130 - 120
    fin = client.get("/api/experts", params={"industry": "Финансы и банки", "availability": "free"}).json()
    assert fin["total"] > 0 and all(e["industry"] == "Финансы и банки" and e["availability_code"] == "free"
                                    for e in fin["items"])
    siem = client.get("/api/experts", params={"q": "siem", "page_size": 100}).json()
    assert siem["total"] > 0 and all("SIEM" in e["skills"] for e in siem["items"])
    exp = client.get("/api/experts", params={"sort": "experience", "page_size": 100}).json()["items"]
    years = [e["experience_years"] for e in exp]
    assert years == sorted(years, reverse=True)
    assert client.get("/api/experts", params={"availability": "maybe"}).status_code == 422


def test_expert_detail(client):
    d = client.get("/api/experts/E001").json()
    e = d["expert"]
    assert e["id"] == "E001" and e["bio"] and e["projects"] and e["languages"]
    assert all(p["year"] for p in e["projects"])
    c = e["contacts"]
    assert c["fictional"] is True and c["email"].endswith("@example.com") and c["email_url"].startswith("mailto:")
    assert re.fullmatch(r"\+7 700 000 \d\d \d\d", c["phone"]) and c["phone_url"].startswith("tel:+7700000")
    assert c["telegram"].startswith("@demo_") and c["telegram_url"] == "https://t.me/" + c["telegram"][1:]
    assert set(c) == {"email", "phone", "telegram", "email_url", "phone_url", "telegram_url", "fictional"}
    assert len(d["similar"]) == 3 and "E001" not in [s["expert"]["id"] for s in d["similar"]]
    assert d["match"] is None


def test_expert_detail_with_query(client):
    top = search(client, Q_SIEM)["results"][0]
    d = client.get(f"/api/experts/{top['expert']['id']}", params={"query": Q_SIEM}).json()
    assert d["match"]["match_percent"] == top["match_percent"]
    assert d["match"]["reasons"][0] == top["reasons"][0]
    # итоговый процент профиля совпадает с карточкой выдачи
    assert d["match"]["score"] == top["score"] and d["match"]["availability_factor"] == top["availability_factor"]


def test_expert_404(client):
    r = client.get("/api/experts/E999")
    assert r.status_code == 404 and "E999" in r.json()["detail"]


# ---------------------------------------------------------------------- дашборд, метрики
def test_stats(client):
    s = client.get("/api/stats").json()
    assert s["experts"] == 130 and s["industries_count"] == 13 and len(s["top_skills"]) == 5
    assert abs(sum(a["share"] for a in s["availability"]) - 1) < 0.01
    assert sum(i["count"] for i in s["industries"]) == 130
    assert all(i["free"] + i["partial"] + i["busy"] == i["count"] for i in s["industries"])
    assert all(1 <= len(i["top_skills"]) <= 5 for i in s["industries"])


def test_metrics(client):
    m = client.get("/api/metrics").json()
    on_disk = json.loads((ROOT / "results" / "metrics.json").read_text(encoding="utf-8"))
    assert m == on_disk
    assert m["sets"]["reference"]["variants"]["hybrid"]["passed"] == 7
    compact = client.get("/api/metrics", params={"compact": True}).json()
    assert "per_query" not in compact["sets"]["dev"] and "hybrid_errors" not in compact


def test_metrics_history(client):
    h = client.get("/api/metrics/history").json()["snapshots"]
    assert [s["id"] for s in h] == ["before", "v1", "current"]
    for s in h:
        on_disk = json.loads((ROOT / s["file"]).read_text(encoding="utf-8"))
        assert s["control_at"] == on_disk["generated_at"]
        assert set(s["sets"]) == {"reference", "dev", "control"}
        assert all(s["sets"][k] == on_disk["sets"][k]["variants"]["hybrid"] for k in s["sets"])
    before, v1, cur = h
    # контрольные v1 — замер 20.11 до правок ШАГА 7; эталоны и dev того же отчёта пересчитаны позже
    assert v1["control_at"] < v1["reference_dev_at"] and before["reference_dev_at"] == before["control_at"]
    assert not before["lang_rule"] and not v1["lang_rule"] and cur["lang_rule"]
    assert cur["sets"]["control"]["passed"] == 14 and v1["sets"]["control"]["r5"] > cur["sets"]["control"]["r5"]


# ---------------------------------------------------------------------- отзывы
def test_feedback(client):
    r = client.post("/api/feedback", json={"query": Q_SIEM, "expert_id": "E001", "verdict": "down", "rank": 1})
    assert r.status_code == 200 and r.json()["status"] == "saved"
    assert ",E001," in FEEDBACK.read_text(encoding="utf-8") and ",down," in FEEDBACK.read_text(encoding="utf-8")
    assert client.post("/api/feedback", json={"query": "x", "expert_id": "E999", "verdict": "up"}).status_code == 404
    assert client.post("/api/feedback", json={"query": "x", "expert_id": "E001", "verdict": "meh"}).status_code == 422


# ---------------------------------------------------------------------- загрузка своей базы
def test_upload_csv(client):
    r = client.post("/api/upload-csv", files={"file": ("my.csv", csv_bytes(110), "text/csv")})
    assert r.status_code == 200, r.text
    u = r.json()
    assert u["experts"] == 110 and u["warnings"] == [] and u["has_contacts"] and u["base"].startswith("csv-")
    d = search(client, Q_SIEM, base=u["base"])
    assert d["base"] == u["base"] and len(d["results"]) == 3
    assert client.get("/api/stats", params={"base": u["base"]}).json()["experts"] == 110
    p = client.get(f"/api/experts/{d['results'][0]['expert']['id']}", params={"base": u["base"]}).json()
    assert p["expert"]["contacts"]["fictional"] is False


def renamed_csv(n: int) -> bytes:
    """n экспертов демо-базы с теми же id, но другими именами: видно, из какой базы пришёл ответ."""
    rows = list(csv.reader(io.StringIO(EXPERTS_CSV.read_text(encoding="utf-8"))))
    i_name = rows[0].index("name")
    for k, row in enumerate(rows[1: n + 1], 1):
        row[i_name] = f"Загруженный Эксперт {k:03d}"
    buf = io.StringIO()
    csv.writer(buf).writerows(rows[: n + 1])
    return buf.getvalue().encode("utf-8")


MINE = "Загруженный Эксперт"


def test_uploaded_base_scopes_search_catalog_profile(client):
    """Своя база: поиск, каталог, профиль, похожие, статистика и отзыв — только по ней; демо-база не меняется."""
    b = client.post("/api/upload-csv", files={"file": ("mine.csv", renamed_csv(110), "text/csv")}).json()["base"]

    d = search(client, Q_SIEM, base=b, k=5)
    assert d["base"] == b and d["total_experts"] == 110 and d["status"] == "ok"
    assert len(d["results"]) == 5 and all(h["expert"]["name"].startswith(MINE) for h in d["results"])
    assert all(h["reasons"] for h in d["results"])
    demo = search(client, Q_SIEM, k=5)
    assert demo["base"] == "demo" and not any(h["expert"]["name"].startswith(MINE) for h in demo["results"])

    # фильтр по отрасли и учёт занятости работают внутри своей базы
    fin = search(client, Q_SIEM, base=b, industry="Финансы и банки")
    assert fin["results"] and all(h["expert"]["industry"] == "Финансы и банки" for h in fin["results"])
    off = search(client, Q_SIEM, base=b, use_availability=False)
    assert all(h["availability_factor"] == 1.0 for h in off["results"])

    lst = client.get("/api/experts", params={"base": b, "page_size": 50}).json()
    assert lst["base"] == b and lst["total"] == 110 and all(e["name"].startswith(MINE) for e in lst["items"])
    assert client.get("/api/experts", params={"base": b, "q": "Загруженный Эксперт 007"}).json()["total"] == 1

    # тот же id, что в демо-базе, — но это другой человек; обоснование и похожие — из своей базы
    eid = d["results"][0]["expert"]["id"]
    p = client.get(f"/api/experts/{eid}", params={"base": b, "query": Q_SIEM}).json()
    assert p["base"] == b and p["expert"]["name"].startswith(MINE) and p["match"]["reasons"]
    assert p["similar"] and all(s["expert"]["name"].startswith(MINE) for s in p["similar"])
    assert not client.get(f"/api/experts/{eid}").json()["expert"]["name"].startswith(MINE)
    missing = client.get("/api/experts/E125", params={"base": b})          # есть в демо, нет в своих 110
    assert missing.status_code == 404 and "E125" in missing.json()["detail"]

    assert client.get("/api/stats", params={"base": b}).json()["experts"] == 110
    r = client.post("/api/feedback", json={"query": Q_SIEM, "expert_id": eid, "verdict": "up", "base": b})
    assert r.status_code == 200 and f",{b}" in FEEDBACK.read_text(encoding="utf-8")


def test_uploaded_base_assistant_offline(client):
    """Офлайн-ассистент ищет по выбранной базе и ссылается только на её экспертов."""
    b = client.post("/api/upload-csv", files={"file": ("mine.csv", renamed_csv(110), "text/csv")}).json()["base"]
    first = client.post("/api/assistant", json={"messages": [{"role": "user", "content": Q_SIEM}], "base": b}).json()
    assert first["state"]["step"] == "urgency"                   # отрасль «банков» найдена в запросе
    last = client.post("/api/assistant", json={"messages": [{"role": "user", "content": Q_SIEM}], "base": b,
                                               "option": "urg:any", "state": first["state"]}).json()
    assert last["experts"] and all(e["name"].startswith(MINE) for e in last["experts"])


def test_unknown_base_has_code(client):
    """Базы нет (сервер перезапускали) — 404 с кодом base_not_found на каждом эндпоинте с base."""
    nope = "csv-000000000000"
    responses = [
        client.post("/api/search", json={"query": Q_SIEM, "base": nope}),
        client.get("/api/experts", params={"base": nope}),
        client.get("/api/experts/E001", params={"base": nope}),
        client.get("/api/stats", params={"base": nope}),
        client.post("/api/feedback", json={"query": "x", "expert_id": "E001", "verdict": "up", "base": nope}),
        client.post("/api/assistant", json={"messages": [{"role": "user", "content": Q_SIEM}], "base": nope}),
    ]
    for r in responses:
        assert r.status_code == 404 and r.json()["detail"]["code"] == "base_not_found", r.text
    # «эксперта нет» в существующей базе — обычная строка, без кода
    assert isinstance(client.get("/api/experts/E999").json()["detail"], str)


def test_upload_csv_small_and_broken(client):
    small = client.post("/api/upload-csv", files={"file": ("small.csv", csv_bytes(50), "text/csv")}).json()
    assert small["experts"] == 50 and [w["code"] for w in small["warnings"]] == ["too_few"]
    bad = client.post("/api/upload-csv", files={"file": ("bad.csv", b"foo,bar\n1,2\n", "text/csv")})
    assert bad.status_code == 400
    empty = client.post("/api/upload-csv", files={"file": ("empty.csv", b"", "text/csv")})
    assert empty.status_code == 400


# ---------------------------------------------------------------------- CORS
def test_cors_settings_from_env():
    """ALLOWED_ORIGINS (хостинг) → прежнее AIID_CORS_ORIGINS → локальный :3000; слеш в конце не мешает."""
    from backend.main import cors_settings

    assert cors_settings({}) == (["http://localhost:3000", "http://127.0.0.1:3000"], None)
    origins, regex = cors_settings({"ALLOWED_ORIGINS": " https://aiid.vercel.app/ , http://localhost:3000 ,"})
    assert origins == ["https://aiid.vercel.app", "http://localhost:3000"] and regex is None
    assert cors_settings({"AIID_CORS_ORIGINS": "https://old.example.com"})[0] == ["https://old.example.com"]
    assert cors_settings({"ALLOWED_ORIGINS": "https://a.app", "AIID_CORS_ORIGINS": "https://b.app"})[0] == ["https://a.app"]
    assert cors_settings({"ALLOWED_ORIGIN_REGEX": r"https://aiid-.*\.vercel\.app"})[1] == r"https://aiid-.*\.vercel\.app"


def test_cors_middleware_with_hosting_origins():
    """Тот же CORSMiddleware, что у приложения, с настройками хостинга: свой сайт и превью — да, чужой — нет."""
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.testclient import TestClient

    from backend.main import cors_settings

    origins, regex = cors_settings({"ALLOWED_ORIGINS": "https://aiid-expert-match.vercel.app/",
                                    "ALLOWED_ORIGIN_REGEX": r"https://aiid-expert-match-[a-z0-9-]+\.vercel\.app"})
    app = FastAPI()
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_origin_regex=regex,
                       allow_methods=["GET", "POST"], allow_headers=["*"])

    @app.get("/ping")
    def ping():
        return {"ok": True}

    c = TestClient(app)
    for origin, allowed in (("https://aiid-expert-match.vercel.app", True),
                            ("https://aiid-expert-match-git-main-user.vercel.app", True),
                            ("https://evil.example.com", False)):
        got = c.get("/ping", headers={"Origin": origin}).headers.get("access-control-allow-origin")
        assert (got == origin) is allowed, origin


def test_cors(client):
    r = client.options("/api/search", headers={"Origin": "http://localhost:3000",
                                               "Access-Control-Request-Method": "POST"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:3000"
    r = client.get("/api/health", headers={"Origin": "http://evil.example.com"})
    assert "access-control-allow-origin" not in r.headers
