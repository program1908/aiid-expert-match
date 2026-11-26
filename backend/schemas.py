"""Pydantic-схемы запросов и ответов API (backend/main.py)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AvailabilityCode = Literal["free", "partial", "busy"]
Lang = Literal["ru", "kz", "en"]
SearchStatus = Literal["ok", "no_strong_match", "no_results", "no_words"]


# ---------------------------------------------------------------------- эксперт
class Contacts(BaseModel):
    email: str | None = None
    phone: str | None = None
    telegram: str | None = None
    email_url: str | None = Field(None, description="mailto:…")
    phone_url: str | None = Field(None, description="tel:…")
    telegram_url: str | None = Field(None, description="https://t.me/…")
    fictional: bool = Field(True, description="контакты вымышленные (демо-база)")


class Project(BaseModel):
    title: str
    year: int | None = None


class ExpertBrief(BaseModel):
    id: str
    name: str
    initials: str
    avatar_color: str
    title: str
    industry: str
    city: str
    experience_years: int
    availability: str = Field(description="как в данных: свободен / частично занят / занят")
    availability_code: AvailabilityCode
    available_from: str | None = Field(None, description="ISO-дата освобождения, если указана")
    rating: float | None = None
    skills: list[str]
    languages: list[str]


class ExpertFull(ExpertBrief):
    bio: str
    projects: list[Project]
    contacts: Contacts


class SimilarExpert(BaseModel):
    expert: ExpertBrief
    similarity: float = Field(description="близость профилей 0..1 (эмбеддинги + символьный TF-IDF)")
    shared_skills: list[str]


class MatchedSkill(BaseModel):
    skill: str = Field(description="навык из профиля")
    query: str = Field(description="требование запроса, которое он закрыл (дословно из запроса)")
    via: Literal["literal", "synonym", "related", "context"]


class Signals(BaseModel):
    bm25: float
    char: float
    semantic: float


class QueryMatch(BaseModel):
    """Почему эксперт подходит под запрос (тот же разбор, что и в выдаче)."""
    query: str
    lang: Lang
    match_percent: int = Field(description="100 × релевантность (без учёта занятости)")
    score: float = Field(description="релевантность × множитель занятости — как в выдаче")
    availability_factor: float
    reasons: list[str]
    matched_skills: list[MatchedSkill]
    matched_requirements: list[str]
    missing_requirements: list[str]


class ExpertDetail(BaseModel):
    base: str
    expert: ExpertFull
    similar: list[SimilarExpert]
    match: QueryMatch | None = None


class ExpertList(BaseModel):
    base: str
    items: list[ExpertBrief]
    total: int
    page: int
    page_size: int
    pages: int
    industries: list[str] = Field(description="все отрасли базы — для фильтра")


# ---------------------------------------------------------------------- поиск
class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    industry: str | None = None
    k: int = Field(3, ge=1, le=10, description="сколько экспертов вернуть (интерфейс: 3 или 5)")
    use_availability: bool = True
    exclude: list[str] = Field(default_factory=list, description="id скрытых экспертов (👎 в этой сессии)")
    lang: Lang | None = Field(None, description="язык обоснований; по умолчанию — язык запроса")
    base: str = "demo"


class Correction(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    from_: str = Field(alias="from")
    to: str


class Requirement(BaseModel):
    label: str = Field(description="как требование звучало в запросе")
    kind: Literal["concept", "term"]
    concepts: list[str] = Field(default_factory=list,
                                description="понятия словаря, в которые разобрано требование (для kind=concept)")
    context: bool = Field(description="отрасль заказчика (контекст), а не навык")
    in_base: bool = Field(description="встречается ли хоть в одном профиле")


class Understood(BaseModel):
    """«Поняли запрос так»."""
    lang: Lang
    concepts: list[str]
    corrections: list[Correction]
    requirements: list[Requirement]
    unknown: list[str]


class SearchHit(BaseModel):
    rank: int
    match_percent: int = Field(description="100 × релевантность (без учёта занятости)")
    score: float = Field(description="итоговый скор ранжирования (с учётом занятости)")
    relevance: float
    availability_factor: float
    expert: ExpertBrief
    reasons: list[str] = Field(description="обоснование — 2–3 пункта на языке запроса, только факты профиля")
    fragment: str | None = Field(None, description="фрагмент опыта, ближайший к запросу")
    matched_skills: list[MatchedSkill]
    matched_requirements: list[str]
    missing_requirements: list[str]
    missing_context: list[str]
    signals: Signals


class SearchResponse(BaseModel):
    query: str
    base: str
    status: SearchStatus
    understood: Understood
    results: list[SearchHit]
    total_experts: int
    elapsed_ms: float = Field(description="поиск + обоснования, мс")


# ---------------------------------------------------------------------- дашборд
class SkillCount(BaseModel):
    skill: str
    count: int
    share: float


class AvailabilityShare(BaseModel):
    code: AvailabilityCode
    label: str
    count: int
    share: float


class IndustryStats(BaseModel):
    industry: str
    count: int
    free: int
    partial: int
    busy: int
    top_skills: list[SkillCount]


class StatsResponse(BaseModel):
    base: str
    experts: int
    industries_count: int
    unique_skills: int
    cities_count: int
    avg_experience: float
    availability: list[AvailabilityShare]
    top_skills: list[SkillCount]
    industries: list[IndustryStats]


# ---------------------------------------------------------------------- метрики
class MetricVariant(BaseModel):
    model_config = ConfigDict(extra="allow")
    label: str
    hit3: float
    p3: float
    r5: float
    mrr: float
    ndcg5: float
    passed: int
    total: int
    avg_ms: float


class MetricSet(BaseModel):
    """variants — сводка по вариантам; per_query (разбор по запросам) проходит как есть, если не compact."""
    model_config = ConfigDict(extra="allow")
    variants: dict[str, MetricVariant]


class MetricsReport(BaseModel):
    """results/metrics.json как есть: неописанные поля (config, files, hybrid_errors…) сохраняются."""
    model_config = ConfigDict(extra="allow")
    generated_at: str
    data_note: str = ""
    experts: int
    model: str | None = None
    noise_note: str = ""
    note: str = ""
    sets: dict[str, MetricSet]


class MetricsSnapshot(BaseModel):
    """Один сохранённый отчёт evaluate.py — только гибрид (вариант поиска, который работает в продукте)."""
    id: Literal["before", "v1", "current"] = Field(
        description="before — исходная версия хакатона; v1 — финальные веса до правки B3; current — results/metrics.json")
    file: str
    control_at: str = Field(description="когда замерены контрольные (время отчёта)")
    reference_dev_at: str = Field(description="когда посчитаны эталоны и dev (могли пересчитываться позже контрольных)")
    weights: dict[str, float]
    lang_rule: bool = Field(description="действует правило B3: для KZ/EN запросов char выключен")
    sets: dict[str, MetricVariant]


class MetricsHistory(BaseModel):
    snapshots: list[MetricsSnapshot]


# ---------------------------------------------------------------------- AI-ассистент (ШАГ 6)
AssistantMode = Literal["claude", "offline"]


class AssistantMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class AssistantRequest(BaseModel):
    """История — только текст реплик (последняя — пользователя). option/state — кнопки офлайн-сценария."""
    messages: list[AssistantMessage] = Field(min_length=1, max_length=40)
    locale: Lang = "ru"
    option: str | None = Field(None, max_length=200, description="значение нажатой кнопки офлайн-режима")
    state: dict | None = Field(None, description="состояние офлайн-сценария из прошлого ответа (как есть)")
    base: str = "demo"


class AssistantOption(BaseModel):
    label: str
    value: str
    kind: Literal["industry", "action"] = "action"


class AssistantExpert(BaseModel):
    """Карточка эксперта в чате — только из результатов поиска/профиля."""
    id: str
    name: str
    initials: str
    avatar_color: str
    title: str
    industry: str
    city: str
    experience_years: int
    availability_code: AvailabilityCode
    available_from: str | None = None
    match_percent: int | None = Field(None, description="итоговый % (с учётом занятости), если был запрос")
    reasons: list[str] = Field(default_factory=list)
    query: str | None = None


class AssistantResponse(BaseModel):
    mode: AssistantMode
    reply: str
    experts: list[AssistantExpert]
    options: list[AssistantOption]
    state: dict | None = None
    notice: Literal["api_error", "timeout", "refusal", "empty", "unverified"] | None = Field(
        None, description="почему ответил офлайн-режим, или что в ответе Claude названы эксперты вне поиска")
    tool_calls: int
    model: str | None = None
    elapsed_ms: float


class AssistantStatus(BaseModel):
    mode: AssistantMode
    model: str | None
    max_tool_calls: int
    timeout_s: float
    reason: Literal["no_key", "no_sdk"] | None = None


# ---------------------------------------------------------------------- отзывы, загрузка, health
class FeedbackRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    expert_id: str
    verdict: Literal["up", "down"]
    rank: int | None = None
    match_percent: int | None = None
    base: str = "demo"


class FeedbackResponse(BaseModel):
    status: Literal["saved"] = "saved"
    expert_id: str
    verdict: Literal["up", "down"]


class Notice(BaseModel):
    code: str
    message: str


class UploadResponse(BaseModel):
    base: str = Field(description="id базы — передавайте в base=… в поиске, каталоге и статистике")
    filename: str
    experts: int
    industries_count: int
    unique_skills: int
    has_contacts: bool
    warnings: list[Notice]


class BaseInfo(BaseModel):
    id: str
    name: str
    experts: int


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    experts: int
    model: str | None
    semantic: bool = Field(description="эмбеддинги загружены (иначе упрощённый режим bm25 + char)")
    startup_seconds: float
    bases: list[BaseInfo]
    synthetic_data: bool = True
