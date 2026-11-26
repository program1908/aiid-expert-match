/**
 * Состояние поиска живёт в адресе страницы (?q=…&industry=…&k=5&avail=0):
 * ссылкой можно поделиться, «Назад» в браузере возвращает прошлый запрос.
 */
export type SearchState = {
  query: string
  industry: string | null // null — все отрасли
  k: 3 | 5
  useAvailability: boolean
}

export const DEFAULT_SEARCH: SearchState = { query: "", industry: null, k: 3, useAvailability: true }

type ParamsLike = { get(name: string): string | null }

export function parseSearchState(params: ParamsLike): SearchState {
  return {
    query: params.get("q")?.trim() ?? "",
    industry: params.get("industry") || null,
    k: params.get("k") === "5" ? 5 : 3,
    useAvailability: params.get("avail") !== "0",
  }
}

export function toSearchParams(state: SearchState): URLSearchParams {
  const p = new URLSearchParams()
  if (state.query.trim()) p.set("q", state.query.trim())
  if (state.industry) p.set("industry", state.industry)
  if (state.k !== 3) p.set("k", String(state.k))
  if (!state.useAvailability) p.set("avail", "0")
  return p
}
