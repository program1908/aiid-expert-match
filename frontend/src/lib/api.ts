/** Клиент REST API (backend/main.py). Адрес — NEXT_PUBLIC_API_URL из .env.local. Типы повторяют backend/schemas.py. */
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "")

/** Ошибка API. status 0 — сервер не ответил (не запущен, нет сети, CORS). code — машинный код (base_not_found). */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
  ) {
    super(message)
    this.name = "ApiError"
  }
}

export const DEMO_BASE = "demo"

let baseLostHandler: ((base: string) => void) | null = null

/** Кто узнаёт, что своей базы на сервере больше нет (lib/active-base.ts возвращает к демо-базе). */
export function setBaseLostHandler(handler: (base: string) => void) {
  baseLostHandler = handler
}

/** base — какая база запрошена: при ответе base_not_found о ней сообщается обработчику. */
async function request<T>(path: string, init?: RequestInit, base?: string): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      // JSON — только для строкового тела; FormData (загрузка CSV) задаёт свой multipart-заголовок сама
      headers: { Accept: "application/json", ...(typeof init?.body === "string" ? { "Content-Type": "application/json" } : {}), ...init?.headers },
    })
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err
    throw new ApiError(err instanceof Error ? err.message : String(err), 0)
  }
  if (!res.ok) {
    let detail = res.statusText
    let code: string | undefined
    try {
      const body = (await res.json()) as { detail?: unknown }
      if (typeof body.detail === "string") detail = body.detail
      else if (body.detail && typeof body.detail === "object") {
        const d = body.detail as { code?: unknown; message?: unknown }
        if (typeof d.message === "string") detail = d.message
        if (typeof d.code === "string") code = d.code
      }
    } catch {
      // тело не JSON — оставляем statusText
    }
    if (code === "base_not_found" && base && base !== DEMO_BASE) baseLostHandler?.(base)
    throw new ApiError(detail, res.status, code)
  }
  return (await res.json()) as T
}

// ---------------------------------------------------------------------- эксперты
export type AvailabilityCode = "free" | "partial" | "busy"
export type QueryLang = "ru" | "kz" | "en"

export type ExpertBrief = {
  id: string
  name: string
  initials: string
  avatar_color: string
  title: string
  industry: string
  city: string
  experience_years: number
  /** как в данных: «свободен» / «частично занят» / «занят» */
  availability: string
  availability_code: AvailabilityCode
  /** ISO-дата освобождения, если указана */
  available_from: string | null
  rating: number | null
  skills: string[]
  languages: string[]
}

export type CatalogMeta = { total: number; industries: string[] }

/** Сколько экспертов в базе и какие отрасли есть — для фильтра на главной. */
export async function getCatalogMeta(base: string, signal?: AbortSignal): Promise<CatalogMeta> {
  const qs = new URLSearchParams({ page_size: "1", base })
  const data = await request<{ total: number; industries: string[] }>(`/api/experts?${qs}`, { signal }, base)
  return { total: data.total, industries: data.industries }
}

export type Contacts = {
  email: string | null
  phone: string | null
  telegram: string | null
  email_url: string | null
  phone_url: string | null
  telegram_url: string | null
  /** контакты вымышленные (демо-база) */
  fictional: boolean
}

export type ExpertFull = ExpertBrief & {
  bio: string
  projects: { title: string; year: number | null }[]
  contacts: Contacts
}

export type SimilarExpert = {
  expert: ExpertBrief
  /** близость профилей 0..1 */
  similarity: number
  shared_skills: string[]
}

/** Почему эксперт подходит под запрос — тот же разбор, что в выдаче. */
export type QueryMatch = {
  query: string
  lang: QueryLang
  match_percent: number
  score: number
  availability_factor: number
  reasons: string[]
  matched_skills: MatchedSkill[]
  matched_requirements: string[]
  missing_requirements: string[]
}

export type ExpertDetail = {
  base: string
  expert: ExpertFull
  similar: SimilarExpert[]
  match: QueryMatch | null
}

/** Профиль эксперта; с query — ещё и обоснование под этот запрос. */
export function getExpert(id: string, query: string | null | undefined, base: string): Promise<ExpertDetail> {
  const qs = new URLSearchParams({ base })
  if (query) qs.set("query", query)
  return request<ExpertDetail>(`/api/experts/${encodeURIComponent(id)}?${qs}`, undefined, base)
}

export type ExpertSort = "id" | "name" | "experience" | "rating"

export type ExpertListParams = {
  base: string
  q?: string
  industry?: string | null
  availability?: AvailabilityCode | null
  sort?: ExpertSort
  page?: number
  page_size?: number
}

export type ExpertList = {
  base: string
  items: ExpertBrief[]
  total: number
  page: number
  page_size: number
  pages: number
  industries: string[]
}

/** Каталог: поиск по имени, должности, навыкам, отрасли и городу; фильтры, сортировка, страницы. */
export function listExperts(p: ExpertListParams): Promise<ExpertList> {
  const qs = new URLSearchParams()
  if (p.q?.trim()) qs.set("q", p.q.trim())
  if (p.industry) qs.set("industry", p.industry)
  if (p.availability) qs.set("availability", p.availability)
  if (p.sort && p.sort !== "id") qs.set("sort", p.sort)
  qs.set("page", String(p.page ?? 1))
  qs.set("page_size", String(p.page_size ?? 12))
  qs.set("base", p.base)
  return request<ExpertList>(`/api/experts?${qs}`, undefined, p.base)
}

// ---------------------------------------------------------------------- поиск
/** Через что навык эксперта закрыл требование запроса. */
export type MatchVia = "literal" | "synonym" | "related" | "context"

export type MatchedSkill = {
  /** навык из профиля */
  skill: string
  /** требование запроса (дословно из запроса) */
  query: string
  via: MatchVia
}

export type Requirement = {
  label: string
  kind: "concept" | "term"
  /** понятия словаря, в которые разобрано требование */
  concepts: string[]
  /** отрасль заказчика (контекст), а не навык */
  context: boolean
  /** встречается ли хоть в одном профиле */
  in_base: boolean
}

export type Understood = {
  lang: QueryLang
  concepts: string[]
  corrections: { from: string; to: string }[]
  requirements: Requirement[]
  unknown: string[]
}

export type SearchHit = {
  rank: number
  /** 100 × релевантность (без учёта занятости) */
  match_percent: number
  /** итоговый скор ранжирования (с учётом занятости) */
  score: number
  relevance: number
  availability_factor: number
  expert: ExpertBrief
  /** 2–3 пункта на языке запроса, только факты профиля; цитаты — в «…» */
  reasons: string[]
  fragment: string | null
  matched_skills: MatchedSkill[]
  matched_requirements: string[]
  missing_requirements: string[]
  missing_context: string[]
}

export type SearchStatus = "ok" | "no_strong_match" | "no_results" | "no_words"

export type SearchResponse = {
  query: string
  base: string
  status: SearchStatus
  understood: Understood
  results: SearchHit[]
  total_experts: number
  /** поиск + обоснования на сервере, мс */
  elapsed_ms: number
}

export type SearchRequest = {
  query: string
  industry: string | null
  k: number
  use_availability: boolean
  /** id скрытых по 👎 в этой сессии */
  exclude: string[]
  /** выбранная база (lib/active-base.ts) */
  base: string
}

export function searchExperts(req: SearchRequest, signal?: AbortSignal): Promise<SearchResponse> {
  return request<SearchResponse>("/api/search", { method: "POST", body: JSON.stringify(req), signal }, req.base)
}

// ---------------------------------------------------------------------- AI-ассистент (backend/assistant.py)
export type AssistantMode = "claude" | "offline"

export type AssistantStatus = {
  mode: AssistantMode
  model: string | null
  max_tool_calls: number
  timeout_s: number
  reason: "no_key" | "no_sdk" | null
}

export type AssistantOption = { label: string; value: string; kind: "industry" | "action" }

export type AssistantExpert = Pick<
  ExpertBrief,
  "id" | "name" | "initials" | "avatar_color" | "title" | "industry" | "city" | "experience_years" | "availability_code" | "available_from"
> & {
  /** итоговый % (с учётом занятости), если был запрос */
  match_percent: number | null
  reasons: string[]
  query: string | null
}

export type AssistantNotice = "api_error" | "timeout" | "refusal" | "empty" | "unverified"

export type AssistantResponse = {
  mode: AssistantMode
  reply: string
  experts: AssistantExpert[]
  options: AssistantOption[]
  state: Record<string, unknown> | null
  notice: AssistantNotice | null
  tool_calls: number
  model: string | null
  elapsed_ms: number
}

export type AssistantRequest = {
  messages: { role: "user" | "assistant"; content: string }[]
  locale: "ru" | "kz" | "en"
  option?: string | null
  state?: Record<string, unknown> | null
  base: string
}

export function getAssistantStatus(): Promise<AssistantStatus> {
  return request<AssistantStatus>("/api/assistant/status")
}

export function askAssistant(req: AssistantRequest): Promise<AssistantResponse> {
  return request<AssistantResponse>("/api/assistant", { method: "POST", body: JSON.stringify(req) }, req.base)
}

// ---------------------------------------------------------------------- отзывы
export type FeedbackRequest = {
  query: string
  expert_id: string
  verdict: "up" | "down"
  rank?: number
  match_percent?: number
  base: string
}

/** Журнал отзывов (results/feedback.csv). На выдачу не влияет — скрытие по 👎 живёт в браузере. */
export function sendFeedback(req: FeedbackRequest): Promise<{ status: "saved" }> {
  return request("/api/feedback", { method: "POST", body: JSON.stringify(req) }, req.base)
}

// ---------------------------------------------------------------------- дашборд и своя база
export type Health = {
  status: "ok"
  experts: number
  model: string | null
  semantic: boolean
  /** базы в памяти сервера: демо и до трёх загруженных */
  bases: { id: string; name: string; experts: number }[]
}

export function getHealth(): Promise<Health> {
  return request<Health>("/api/health")
}

export type SkillCount = { skill: string; count: number; share: number }

export type IndustryStats = {
  industry: string
  count: number
  free: number
  partial: number
  busy: number
  top_skills: SkillCount[]
}

export type StatsResponse = {
  base: string
  experts: number
  industries_count: number
  unique_skills: number
  cities_count: number
  avg_experience: number
  availability: { code: AvailabilityCode; label: string; count: number; share: number }[]
  top_skills: SkillCount[]
  industries: IndustryStats[]
}

export function getStats(base: string, top = 5): Promise<StatsResponse> {
  return request(`/api/stats?${new URLSearchParams({ base, top: String(top) })}`, undefined, base)
}

export type UploadResponse = {
  /** id базы — передаётся в base=… статистики */
  base: string
  filename: string
  experts: number
  industries_count: number
  unique_skills: number
  has_contacts: boolean
  warnings: { code: string; message: string }[]
}

/** Своя база из CSV (колонки — data/SCHEMA.md). Живёт в памяти сервера до перезапуска, не больше трёх сразу. */
export function uploadCsv(file: File): Promise<UploadResponse> {
  const body = new FormData()
  body.append("file", file)
  return request("/api/upload-csv", { method: "POST", body })
}

// ---------------------------------------------------------------------- метрики (results/metrics*.json)
export type MetricSetKey = "reference" | "dev" | "control"
export type MetricVariantKey = "tfidf" | "bm25" | "embeddings" | "hybrid_no_synonyms" | "hybrid_no_model" | "hybrid" | "hybrid_no_availability"

export type MetricVariant = {
  label: string
  hit3: number
  p3: number
  r5: number
  mrr: number
  ndcg5: number
  passed: number
  total: number
  avg_ms: number
  /** 95% бутстреп-интервалы */
  ci95?: { hit3?: [number, number]; mrr?: [number, number] }
}

export type MetricsReport = {
  generated_at: string
  reference_dev_updated_at?: string
  experts: number
  model: string | null
  config?: { weights?: Record<string, number>; availability_factors?: Record<string, number> }
  sets: Partial<Record<MetricSetKey, { variants: Partial<Record<MetricVariantKey, MetricVariant>> }>>
}

export function getMetrics(): Promise<MetricsReport> {
  return request("/api/metrics?compact=true")
}

export type MetricsSnapshot = {
  id: "before" | "v1" | "current"
  file: string
  /** когда замерены контрольные (время отчёта) */
  control_at: string
  /** когда посчитаны эталоны и dev */
  reference_dev_at: string
  weights: Record<string, number>
  lang_rule: boolean
  sets: Partial<Record<MetricSetKey, MetricVariant>>
}

export function getMetricsHistory(): Promise<{ snapshots: MetricsSnapshot[] }> {
  return request("/api/metrics/history")
}
