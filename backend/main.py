"""AIID Expert Match — REST API поверх существующего движка поиска (src/). Данные синтетические.

Запуск из корня проекта:
    .venv\\Scripts\\python.exe -m uvicorn backend.main:app --port 8000
    .venv\\Scripts\\python.exe -m backend.main                      # то же самое
Документация: http://localhost:8000/docs

Модель model2vec и индекс демо-базы строятся ОДИН раз при старте (~10 с), дальше поиск — десятки мс.
Логика поиска, веса и словарь не меняются: API только вызывает ExpertSearch и explain_results.
Переменные окружения: AIID_NO_MODEL=1 — без эмбеддингов; ALLOWED_ORIGINS (прежнее имя AIID_CORS_ORIGINS) — адреса
фронтенда через запятую, ALLOWED_ORIGIN_REGEX — шаблон адресов (превью Vercel);
AIID_FEEDBACK — путь к журналу отзывов (по умолчанию results/feedback.csv).
AI-ассистент (backend/assistant.py): ANTHROPIC_API_KEY, ANTHROPIC_MODEL (по умолчанию claude-sonnet-5-5),
ASSISTANT_MAX_TOKENS, ASSISTANT_MAX_TOOL_CALLS (≤ 5), ASSISTANT_TIMEOUT, ASSISTANT_EFFORT — из окружения или .env
в корне (уже заданные переменные окружения важнее .env). Без ключа ассистент работает в офлайн-режиме на правилах.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import logging
import math
import os
import re
import threading
import time
from collections import OrderedDict
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Literal

import numpy as np
import pandas as pd
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from backend import assistant
from backend import schemas as S
from src.config import MODEL_ID, SearchConfig
from src.explain import detect_lang, explain_results
from src.feedback import record
from src.loader import ROOT, load_experts
from src.search import ExpertSearch, QueryInfo, SearchResult, load_model
from src.textproc import content_words, normalize

log = logging.getLogger("aiid.api")
assistant.load_env_file(ROOT / ".env")            # ключ ассистента — только на бэкенде, значения не логируются
METRICS_JSON = ROOT / "results" / "metrics.json"
# история «было → стало» для /metrics: исходная версия хакатона → финальные веса (до B3) → текущий отчёт
METRIC_SNAPSHOTS = (("before", "metrics_before.json"), ("v1", "metrics_v1.json"), ("current", "metrics.json"))
DEMO = "demo"
WEAK_MATCH = 30                  # % у лучшего эксперта, ниже которого «сильных совпадений нет» (как в legacy)
MIN_BASE = 100                   # по условию кейса база — от 100 экспертов
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_UPLOADED_BASES = 3
AVAILABILITY_CODES = {"свободен": "free", "частично занят": "partial", "занят": "busy"}
AVAILABILITY_LABELS = {v: k for k, v in AVAILABILITY_CODES.items()}
# фон аватара, если в CSV нет avatar_color (тот же набор, что в src/generate.py)
AVATAR_COLORS = ["#4F46E5", "#7C3AED", "#A21CAF", "#BE185D", "#E11D48", "#C2410C",
                 "#B45309", "#047857", "#0F766E", "#0E7490", "#0369A1", "#475569"]
HEX_RE = re.compile(r"#[0-9A-Fa-f]{6}")
PROJECT_RE = re.compile(r"^(.*?)\s*\((\d{4})\)\s*$")


# ---------------------------------------------------------------------- состояние: база = индекс движка
@dataclass
class Base:
    id: str
    name: str
    engine: ExpertSearch
    fictional: bool                          # контакты вымышленные (демо-база)
    lock: threading.Lock = field(default_factory=threading.Lock)
    pos: dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.pos = {str(e): i for i, e in enumerate(self.engine.df["id"])}

    @property
    def df(self) -> pd.DataFrame:
        return self.engine.df


class State:
    model = None
    startup_seconds = 0.0
    bases: OrderedDict[str, Base] = OrderedDict()


state = State()


def _load() -> None:
    t0 = time.perf_counter()
    state.model = None if os.environ.get("AIID_NO_MODEL") == "1" else load_model()
    engine = ExpertSearch(model=state.model, use_model=state.model is not None)
    state.bases = OrderedDict({DEMO: Base(DEMO, "Демо-база (синтетические данные)", engine, fictional=True)})
    state.startup_seconds = round(time.perf_counter() - t0, 1)
    log.info("движок готов: %d экспертов, модель %s, %.1f с", engine.n,
             MODEL_ID if engine.has_model else "нет", state.startup_seconds)


@asynccontextmanager
async def lifespan(_: FastAPI):
    _load()
    yield


app = FastAPI(title="AIID Expert Match API", version="2.0.0", lifespan=lifespan,
              description="Гибридный поиск экспертов (BM25 + символьный TF-IDF + model2vec) с обоснованиями. "
                          "Работает офлайн. Данные и контакты синтетические.")
DEFAULT_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000"


def cors_settings(env: dict[str, str] | None = None) -> tuple[list[str], str | None]:
    """С каких сайтов браузеру можно ходить в API.

    ALLOWED_ORIGINS — адреса через запятую (на хостинге: адрес фронтенда, например https://….vercel.app);
    AIID_CORS_ORIGINS — прежнее имя той же переменной; без них — локальный фронтенд :3000.
    ALLOWED_ORIGIN_REGEX — необязательный шаблон, например для превью-адресов Vercel. Слеш в конце адреса отбрасывается:
    браузер присылает Origin без него.
    """
    env = os.environ if env is None else env
    raw = env.get("ALLOWED_ORIGINS") or env.get("AIID_CORS_ORIGINS") or DEFAULT_ORIGINS
    origins = [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
    return origins, (env.get("ALLOWED_ORIGIN_REGEX") or "").strip() or None


_origins, _origin_regex = cors_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_origin_regex=_origin_regex,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def get_base(base_id: str) -> Base:
    base = state.bases.get(base_id)
    if base is None:
        # код отличает «базы нет» (сервер перезапускали — свои базы живут в памяти) от «эксперта нет»:
        # фронтенд по нему возвращается к демо-базе и объясняет почему
        raise HTTPException(404, {"code": "base_not_found",
                                  "message": f"База «{base_id}» не найдена — загрузите CSV заново или используйте base=demo."})
    return base


# ---------------------------------------------------------------------- преобразование профиля
def _str(v) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ""
    return str(v).strip()


def _list(v) -> list[str]:
    if isinstance(v, (list, tuple)):
        return [str(x).strip() for x in v if str(x).strip()]
    return [p.strip() for p in re.split(r"[;|]", _str(v)) if p.strip()]


def _rating(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else round(f, 1)


def initials(name: str) -> str:
    parts = [p for p in re.split(r"\s+", name.strip()) if p]
    return "".join(p[0] for p in parts[:2]).upper() or "?"


def avatar_color(row: dict) -> str:
    c = _str(row.get("avatar_color"))
    if HEX_RE.fullmatch(c):
        return c.upper()
    h = int(hashlib.sha1(_str(row.get("id")).encode()).hexdigest(), 16)
    return AVATAR_COLORS[h % len(AVATAR_COLORS)]


def projects(v) -> list[S.Project]:
    out = []
    for p in _list(v):
        m = PROJECT_RE.match(p)
        out.append(S.Project(title=m.group(1), year=int(m.group(2))) if m else S.Project(title=p))
    return out


def contacts(row: dict, fictional: bool) -> S.Contacts:
    email, phone = _str(row.get("email")) or None, _str(row.get("phone")) or None
    tg = _str(row.get("telegram")) or None
    nick = tg.lstrip("@") if tg else ""
    return S.Contacts(
        email=email, phone=phone, telegram=tg,
        email_url=f"mailto:{email}" if email else None,
        phone_url="tel:" + re.sub(r"[^\d+]", "", phone) if phone else None,
        telegram_url=f"https://t.me/{nick}" if re.fullmatch(r"[A-Za-z0-9_]{5,32}", nick) else None,
        fictional=fictional,
    )


def brief(row: dict) -> S.ExpertBrief:
    status = _str(row.get("availability")) or "свободен"
    return S.ExpertBrief(
        id=_str(row["id"]), name=_str(row.get("name")) or _str(row["id"]), initials=initials(_str(row.get("name"))),
        avatar_color=avatar_color(row), title=_str(row.get("title")), industry=_str(row.get("industry")),
        city=_str(row.get("city")), experience_years=int(row.get("experience_years") or 0),
        availability=status, availability_code=AVAILABILITY_CODES.get(status, "free"),
        available_from=_str(row.get("available_from")) or None, rating=_rating(row.get("rating")),
        skills=_list(row.get("skills_list", row.get("skills"))), languages=_list(row.get("languages")),
    )


def full(row: dict, fictional: bool) -> S.ExpertFull:
    return S.ExpertFull(**brief(row).model_dump(), bio=_str(row.get("bio")), projects=projects(row.get("projects")),
                        contacts=contacts(row, fictional))


def row_of(base: Base, i: int) -> dict:
    return base.df.iloc[i].to_dict()


# ---------------------------------------------------------------------- разбор запроса и выдача
def looks_like_typo(a: str, b: str) -> bool:
    """Показываем только исправления опечаток, а не другие формы слова («ритейла → ритейл»)."""
    if a.startswith(b) or b.startswith(a):
        return False
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.84


def understood(info: QueryInfo | None, lang: str, engine: ExpertSearch | None = None) -> S.Understood:
    if info is None:
        return S.Understood(lang=lang, concepts=[], corrections=[], requirements=[], unknown=[])
    title = engine.syn.title if engine is not None else str
    return S.Understood(
        lang=lang, concepts=info.concepts,
        corrections=[S.Correction(**{"from": a, "to": b}) for a, b in info.corrections if looks_like_typo(a, b)],
        # «слово запроса → понятие словаря»: те же названия, что и в concepts
        requirements=[S.Requirement(label=u.label, kind=u.kind, concepts=list(dict.fromkeys(title(g) for g in u.groups)),
                                    context=u.context, in_base=u.weight > 0)
                      for u in info.units],
        unknown=info.unknown,
    )


def hit(r: SearchResult, reasons: list[str], fragment: str | None) -> S.SearchHit:
    return S.SearchHit(
        rank=r.rank, match_percent=r.match_percent, score=r.score, relevance=r.relevance,
        availability_factor=r.availability_factor, expert=brief(r.expert), reasons=reasons, fragment=fragment,
        matched_skills=[S.MatchedSkill(**m) for m in r.matched_skills],
        matched_requirements=list(dict.fromkeys(r.matched_requirements)),
        missing_requirements=r.missing_requirements, missing_context=r.missing_context,
        signals=S.Signals(bm25=r.bm25, char=r.char, semantic=r.semantic),
    )


def similar(base: Base, i: int, k: int = 3) -> list[S.SimilarExpert]:
    """Похожие профили: косинус эмбеддингов профиля + символьный TF-IDF (без модели — только TF-IDF)."""
    eng = base.engine
    sim = (eng.char_docs @ eng.char_docs[i].T).toarray().ravel()
    if eng.has_model:
        sim = 0.5 * sim + 0.5 * (eng.doc_emb @ eng.doc_emb[i])
    sim[i] = -np.inf
    own = set(_list(row_of(base, i).get("skills_list")))
    out = []
    for j in np.argsort(-sim, kind="stable")[:k]:
        row = row_of(base, int(j))
        out.append(S.SimilarExpert(expert=brief(row), similarity=round(float(max(sim[j], 0.0)), 3),
                                   shared_skills=[s for s in _list(row.get("skills_list")) if s in own]))
    return out


# ---------------------------------------------------------------------- эндпоинты
@app.get("/api/health", response_model=S.HealthResponse, tags=["service"])
def health():
    demo = state.bases[DEMO]
    return S.HealthResponse(
        experts=demo.engine.n, model=MODEL_ID if demo.engine.has_model else None, semantic=demo.engine.has_model,
        startup_seconds=state.startup_seconds,
        bases=[S.BaseInfo(id=b.id, name=b.name, experts=b.engine.n) for b in state.bases.values()],
    )


@app.post("/api/search", response_model=S.SearchResponse, tags=["search"])
def search(req: S.SearchRequest):
    base = get_base(req.base)
    query = req.query.strip()
    lang = req.lang or detect_lang(query)
    t0 = time.perf_counter()
    if not content_words(query):
        # «???», «нужен эксперт!» — искать не по чему: не показываем случайных экспертов с 0 %
        return S.SearchResponse(query=query, base=base.id, status="no_words", understood=understood(None, lang),
                                results=[], total_experts=base.engine.n, elapsed_ms=0.0)
    with base.lock:
        results, info = base.engine.search_with_info(query, k=req.k, industry=req.industry or None,
                                                     consider_availability=req.use_availability,
                                                     exclude=req.exclude)
        explanations = explain_results(base.engine, results, info, lang=lang)
    elapsed = (time.perf_counter() - t0) * 1000
    if not results:
        status = "no_results"
    elif results[0].match_percent < WEAK_MATCH:
        status = "no_strong_match"
    else:
        status = "ok"
    return S.SearchResponse(
        query=query, base=base.id, status=status, understood=understood(info, lang, base.engine),
        results=[hit(r, ex.bullets, ex.fragment) for r, ex in zip(results, explanations)],
        total_experts=base.engine.n, elapsed_ms=round(elapsed, 1),
    )


@app.get("/api/experts", response_model=S.ExpertList, tags=["experts"])
def list_experts(
    industry: str | None = None,
    availability: str | None = Query(None, description="free | partial | busy (или как в данных)"),
    q: str | None = Query(None, description="поиск по имени, должности, навыкам, отрасли, городу"),
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=100),
    sort: Literal["id", "name", "experience", "rating"] = "id",
    order: Literal["asc", "desc"] | None = Query(None, description="по умолчанию: id/name — asc, иначе desc"),
    base: str = DEMO,
):
    b = get_base(base)
    df = b.df
    mask = pd.Series(True, index=df.index)
    if industry:
        mask &= df["industry"].str.lower() == industry.strip().lower()
    if availability:
        a = availability.strip().lower()
        status = AVAILABILITY_LABELS.get(a, a)
        if status not in AVAILABILITY_CODES:
            raise HTTPException(422, "availability: free | partial | busy")
        mask &= df["availability"] == status
    if q and q.strip():
        hay = (df["name"] + " " + df["title"] + " " + df["skills"] + " " + df["industry"] + " "
               + df["city"]).map(normalize)
        for token in normalize(q).split():
            mask &= hay.str.contains(token, regex=False)
    sub = df[mask]
    key = {"id": "id", "name": "name", "experience": "experience_years", "rating": "rating"}[sort]
    asc = (order or ("asc" if sort in ("id", "name") else "desc")) == "asc"
    sub = sub.sort_values([key, "id"], ascending=[asc, True], kind="stable", na_position="last")
    total = len(sub)
    pages = max(1, math.ceil(total / page_size))
    chunk = sub.iloc[(page - 1) * page_size: page * page_size]
    return S.ExpertList(base=b.id, items=[brief(r) for r in chunk.to_dict("records")], total=total, page=page,
                        page_size=page_size, pages=pages, industries=sorted(df["industry"].unique().tolist()))


@app.get("/api/experts/{expert_id}", response_model=S.ExpertDetail, tags=["experts"])
def get_expert(expert_id: str, query: str | None = Query(None, description="запрос, с которого пришли: "
                                                                          "добавит обоснование «почему подходит»"),
               base: str = DEMO):
    b = get_base(base)
    i = b.pos.get(expert_id)
    if i is None:
        raise HTTPException(404, f"Эксперт {expert_id} не найден")
    match = None
    if query and content_words(query):
        others = [e for e in b.pos if e != expert_id]
        lang = detect_lang(query)
        with b.lock:
            # тот же поиск, но в выдаче только этот эксперт — разбор требований и обоснование как в результатах
            res, info = b.engine.search_with_info(query.strip(), k=1, exclude=others)
            ex = explain_results(b.engine, res, info, lang=lang)
        r = res[0]
        match = S.QueryMatch(query=query.strip(), lang=lang, match_percent=r.match_percent, score=r.score,
                             availability_factor=r.availability_factor, reasons=ex[0].bullets,
                             matched_skills=[S.MatchedSkill(**m) for m in r.matched_skills],
                             matched_requirements=list(dict.fromkeys(r.matched_requirements)),
                             missing_requirements=r.missing_requirements)
    return S.ExpertDetail(base=b.id, expert=full(row_of(b, i), b.fictional), similar=similar(b, i), match=match)


@app.get("/api/stats", response_model=S.StatsResponse, tags=["dashboard"])
def stats(base: str = DEMO, top: int = Query(5, ge=1, le=20)):
    b = get_base(base)
    df = b.df
    n = len(df)

    def top_skills(sub: pd.DataFrame) -> list[S.SkillCount]:
        sk = sub["skills_list"].explode().dropna()
        sk = sk[sk != ""]
        return [S.SkillCount(skill=s, count=int(c), share=round(c / len(sub), 3) if len(sub) else 0.0)
                for s, c in sk.value_counts().head(top).items()]

    av = df["availability"].value_counts()
    skills = df["skills_list"].explode().dropna()
    industries = []
    for ind, cnt in df["industry"].value_counts().items():
        sub = df[df["industry"] == ind]
        a = sub["availability"].value_counts()
        industries.append(S.IndustryStats(industry=ind, count=int(cnt), free=int(a.get("свободен", 0)),
                                          partial=int(a.get("частично занят", 0)), busy=int(a.get("занят", 0)),
                                          top_skills=top_skills(sub)))
    return S.StatsResponse(
        base=b.id, experts=n, industries_count=int(df["industry"].nunique()),
        unique_skills=int(skills[skills != ""].nunique()), cities_count=int(df["city"].replace("", np.nan).nunique()),
        avg_experience=round(float(df["experience_years"].mean()), 1) if n else 0.0,
        availability=[S.AvailabilityShare(code=code, label=label, count=int(av.get(label, 0)),
                                          share=round(int(av.get(label, 0)) / n, 3) if n else 0.0)
                      for label, code in AVAILABILITY_CODES.items()],
        top_skills=top_skills(df), industries=industries,
    )


@app.get("/api/metrics", response_model=S.MetricsReport, tags=["dashboard"])
def metrics(compact: bool = Query(False, description="без разбора по запросам (per_query, hybrid_errors)")):
    try:
        data = json.loads(METRICS_JSON.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise HTTPException(404, "Нет results/metrics.json — запустите evaluate.py") from None
    if compact:
        data.pop("hybrid_errors", None)
        for s in data.get("sets", {}).values():
            s.pop("per_query", None)
    return data


@app.get("/api/metrics/history", response_model=S.MetricsHistory, tags=["dashboard"])
def metrics_history():
    """Гибрид по трём наборам в каждом сохранённом отчёте: metrics_before → metrics_v1 → metrics.json.

    Даты честные: эталоны и dev могли пересчитываться позже контрольных (reference_dev_updated_at),
    контрольные — время всего отчёта (generated_at). Отсутствующие файлы пропускаются.
    """
    snaps = []
    for sid, name in METRIC_SNAPSHOTS:
        try:
            data = json.loads((ROOT / "results" / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        cfg = data.get("config", {})
        snaps.append(S.MetricsSnapshot(
            id=sid, file=f"results/{name}", control_at=data["generated_at"],
            reference_dev_at=data.get("reference_dev_updated_at") or data["generated_at"],
            weights=cfg.get("weights", {}), lang_rule=bool(cfg.get("lang_rule")),
            sets={k: s["variants"]["hybrid"] for k, s in data.get("sets", {}).items() if "hybrid" in s.get("variants", {})},
        ))
    if not snaps:
        raise HTTPException(404, "Нет сохранённых отчётов в results/ — запустите evaluate.py")
    return S.MetricsHistory(snapshots=snaps)


@app.post("/api/feedback", response_model=S.FeedbackResponse, tags=["search"])
def feedback(req: S.FeedbackRequest):
    b = get_base(req.base)
    i = b.pos.get(req.expert_id)
    if i is None:
        raise HTTPException(404, f"Эксперт {req.expert_id} не найден")
    # журнал отзывов (results/feedback.csv); на выдачу не влияет — скрытие по 👎 живёт на клиенте
    record(req.query, req.expert_id, _str(row_of(b, i).get("name")), req.verdict, req.rank or 0,
           req.match_percent or 0, b.id)
    return S.FeedbackResponse(expert_id=req.expert_id, verdict=req.verdict)


@app.post("/api/upload-csv", response_model=S.UploadResponse, tags=["experts"])
def upload_csv(file: UploadFile = File(..., description="CSV экспертов (UTF-8 или cp1251; колонки — data/SCHEMA.md)")):
    raw = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Файл больше 20 МБ")
    if not raw.strip():
        raise HTTPException(400, "Файл пустой")
    try:
        df = load_experts(raw)
    except Exception as exc:              # битый CSV — понятная ошибка, демо-база остаётся
        raise HTTPException(400, f"Не удалось прочитать CSV: {exc}") from None
    if not len(df) or not ((df["skills"] != "") | (df["bio"] != "") | (df["title"] != "")).any():
        raise HTTPException(400, "В файле нет навыков, должностей или описаний — искать не по чему")

    base_id = "csv-" + hashlib.sha1(raw).hexdigest()[:12]
    if base_id in state.bases:
        state.bases.move_to_end(base_id)
        b = state.bases[base_id]
    else:
        # эмбеддинги своей базы в файл не кешируем, чтобы не затирать кеш демо-базы
        engine = ExpertSearch(experts=df, config=SearchConfig(emb_cache=None), model=state.model,
                              use_model=state.model is not None)
        b = Base(base_id, file.filename or "upload.csv", engine, fictional=False)
        state.bases[base_id] = b
        uploaded = [k for k in state.bases if k != DEMO]
        for old in uploaded[:-MAX_UPLOADED_BASES]:
            state.bases.pop(old, None)

    d = b.df
    warnings = []
    if len(d) < MIN_BASE:
        warnings.append(S.Notice(code="too_few", message=f"В базе {len(d)} экспертов — по условию кейса нужно "
                                                         f"от {MIN_BASE}. Поиск работает, но выбор будет беднее."))
    has_contacts = bool((d[["email", "phone", "telegram"]] != "").any(axis=None))
    skills = d["skills_list"].explode().dropna()
    return S.UploadResponse(base=b.id, filename=b.name, experts=len(d), industries_count=int(d["industry"].nunique()),
                            unique_skills=int(skills[skills != ""].nunique()), has_contacts=has_contacts,
                            warnings=warnings)


# ---------------------------------------------------------------------- AI-ассистент (ШАГ 6)
# отраслевое понятие словаря → отрасль базы (названия групп совпадают с началом названия отрасли, кроме агро)
INDUSTRY_ALIASES = {"сельское хозяйство": "агросектор"}


def industry_of_query(b: Base, text: str) -> str | None:
    """Отрасль заказчика, если она названа в запросе («банков», «мұнай», «retail») — для офлайн-ассистента."""
    with b.lock:
        info = b.engine.analyze(text)
    titles = [b.engine.syn.title(g) for u in info.units if u.context for g in u.groups]
    industries = sorted(b.df["industry"].unique().tolist())
    for title in titles:
        t = INDUSTRY_ALIASES.get(title, title).lower()
        for ind in industries:
            if ind.lower().startswith(t):
                return ind
    return None


def assistant_backend(base_id: str) -> assistant.SearchBackend:
    b = get_base(base_id)
    return assistant.SearchBackend(
        search=search,
        expert=lambda expert_id, query: get_expert(expert_id, query=query, base=b.id),
        industries=sorted(b.df["industry"].unique().tolist()),
        expert_ids=set(b.pos),
        industry_of_query=lambda text: industry_of_query(b, text),
        base=b.id,
    )


@app.get("/api/assistant/status", response_model=S.AssistantStatus, tags=["assistant"])
def assistant_status():
    """Какой режим ответит: claude (ключ и SDK есть) или offline. Ключ не раскрывается."""
    return assistant.status()


@app.post("/api/assistant", response_model=S.AssistantResponse, tags=["assistant"])
def assistant_chat(req: S.AssistantRequest):
    """Чат с ассистентом: Claude с инструментами search_experts / get_expert или офлайн-режим на правилах.
    При любой ошибке API, таймауте или отказе модели — автоматически офлайн-режим (поле notice)."""
    if req.messages[-1].role != "user":
        raise HTTPException(422, "Последнее сообщение должно быть от пользователя")
    return assistant.respond(req, assistant_backend(req.base))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="127.0.0.1", port=int(os.environ.get("PORT", "8000")))
