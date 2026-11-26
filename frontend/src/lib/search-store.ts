import { useCallback, useEffect, useSyncExternalStore } from "react"

import { useActiveBase } from "./active-base"
import { searchExperts, type SearchRequest, type SearchResponse } from "./api"

/**
 * Кеш ответов /api/search в памяти вкладки (без библиотек): одинаковый запрос не уходит на сервер дважды,
 * «Назад» в браузере показывает прошлую выдачу мгновенно. Живёт до перезагрузки страницы.
 */
export type SearchEntry =
  | { status: "loading" }
  | { status: "success"; data: SearchResponse }
  | { status: "error"; error: unknown }

const MAX_ENTRIES = 40
const cache = new Map<string, SearchEntry>()
const listeners = new Set<() => void>()

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

function put(key: string, entry: SearchEntry) {
  cache.delete(key) // порядок вставки = давность использования
  cache.set(key, entry)
  for (const old of cache.keys()) {
    if (cache.size <= MAX_ENTRIES) break
    cache.delete(old)
  }
  for (const l of listeners) l()
}

function load(key: string, req: SearchRequest, force = false) {
  const cur = cache.get(key)
  if (!force && cur && cur.status !== "error") return
  put(key, { status: "loading" })
  searchExperts(req).then(
    (data) => put(key, { status: "success", data }),
    (error: unknown) => put(key, { status: "error", error }),
  )
}

export type SearchParams = {
  query: string
  industry: string | null
  k: number
  useAvailability: boolean
  /** id скрытых экспертов, отсортированы */
  exclude: readonly string[]
}

/** Ключ кеша включает базу: тот же запрос в своей базе — другая выдача (и те же id — другие люди). */
function keyOf(base: string | undefined, p: Omit<SearchParams, "exclude">, exclude: readonly string[]) {
  return JSON.stringify([base, p.query, p.industry, p.k, p.useAvailability, exclude])
}

/**
 * Выдача для запроса. Пока ищем замену скрытому эксперту (exclude изменился), возвращаем прошлую полную
 * выдачу без скрытых — карточка исчезает сразу, а следующий эксперт появляется, когда придёт ответ.
 */
export function useSearchResults(p: SearchParams) {
  const { query, industry, k, useAvailability } = p
  const base = useActiveBase()
  const excludeKey = JSON.stringify(p.exclude)
  const key = keyOf(base, p, p.exclude)
  const fullKey = keyOf(base, p, [])

  const entry = useSyncExternalStore(subscribe, () => cache.get(key), () => undefined)
  const full = useSyncExternalStore(subscribe, () => cache.get(fullKey), () => undefined)

  // до гидратации база неизвестна (undefined) — не ищем, чтобы не показать демо-выдачу вместо своей базы
  useEffect(() => {
    if (!query || !base) return
    const exclude = JSON.parse(excludeKey) as string[]
    load(keyOf(base, { query, industry, k, useAvailability }, exclude), {
      query,
      industry,
      k,
      use_availability: useAvailability,
      exclude,
      base,
    })
  }, [base, query, industry, k, useAvailability, excludeKey])

  const retry = useCallback(() => {
    if (!base) return
    const exclude = JSON.parse(excludeKey) as string[]
    load(keyOf(base, { query, industry, k, useAvailability }, exclude), { query, industry, k, use_availability: useAvailability, exclude, base }, true)
  }, [base, query, industry, k, useAvailability, excludeKey])

  const fallback = entry?.status !== "success" && key !== fullKey && full?.status === "success" ? full.data : null
  return { entry, fallback, retry }
}
