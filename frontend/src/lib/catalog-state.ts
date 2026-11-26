import type { AvailabilityCode, ExpertSort } from "./api"

/**
 * Состояние каталога /experts живёт в адресе (?q=…&industry=…&avail=free&sort=name&page=2):
 * ссылкой можно поделиться, «Назад» возвращает прошлую страницу или фильтр.
 */
export type CatalogState = {
  q: string
  industry: string | null
  avail: AvailabilityCode | null
  sort: ExpertSort
  page: number
}

export const DEFAULT_CATALOG: CatalogState = { q: "", industry: null, avail: null, sort: "id", page: 1 }
export const CATALOG_PAGE_SIZE = 12

const AVAIL: AvailabilityCode[] = ["free", "partial", "busy"]
export const SORTS: ExpertSort[] = ["id", "name", "experience", "rating"]

type ParamsLike = { get(name: string): string | null }

export function parseCatalogState(p: ParamsLike): CatalogState {
  const avail = p.get("avail") as AvailabilityCode | null
  const sort = p.get("sort") as ExpertSort | null
  const page = Number.parseInt(p.get("page") ?? "1", 10)
  return {
    q: p.get("q") ?? "",
    industry: p.get("industry") || null,
    avail: avail && AVAIL.includes(avail) ? avail : null,
    sort: sort && SORTS.includes(sort) ? sort : "id",
    page: Number.isFinite(page) && page > 1 ? page : 1,
  }
}

export function toCatalogParams(s: CatalogState): URLSearchParams {
  const p = new URLSearchParams()
  if (s.q.trim()) p.set("q", s.q)
  if (s.industry) p.set("industry", s.industry)
  if (s.avail) p.set("avail", s.avail)
  if (s.sort !== "id") p.set("sort", s.sort)
  if (s.page > 1) p.set("page", String(s.page))
  return p
}

export function isFiltered(s: CatalogState): boolean {
  return !!(s.q.trim() || s.industry || s.avail || s.sort !== "id")
}
