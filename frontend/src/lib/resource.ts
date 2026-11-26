import { useCallback, useEffect, useSyncExternalStore } from "react"

import { useActiveBase } from "./active-base"

/**
 * Кеш ответов API в памяти вкладки (без библиотек): одинаковый запрос не уходит на сервер дважды,
 * «Назад» и повторное открытие профиля показывают данные сразу. Живёт до перезагрузки страницы.
 * Ключ — аргументы загрузчика (JSON), поэтому хук принимает примитивы, а не функцию.
 */
export type Resource<T> = { status: "loading" } | { status: "success"; data: T } | { status: "error"; error: unknown }

export function createResource<A extends unknown[], T>(fetcher: (...args: A) => Promise<T>, maxEntries = 40) {
  const cache = new Map<string, Resource<T>>()
  const listeners = new Set<() => void>()

  function subscribe(listener: () => void) {
    listeners.add(listener)
    return () => {
      listeners.delete(listener)
    }
  }

  function put(key: string, entry: Resource<T>) {
    cache.delete(key) // порядок вставки = давность использования
    cache.set(key, entry)
    for (const old of cache.keys()) {
      if (cache.size <= maxEntries) break
      cache.delete(old)
    }
    for (const l of listeners) l()
  }

  function load(key: string, force = false) {
    const cur = cache.get(key)
    if (!force && cur && cur.status !== "error") return
    put(key, { status: "loading" })
    fetcher(...(JSON.parse(key) as A)).then(
      (data) => put(key, { status: "success", data }),
      (error: unknown) => put(key, { status: "error", error }),
    )
  }

  /** args = null — ничего не загружать. */
  function useResource(args: A | null) {
    const key = args ? JSON.stringify(args) : null
    const entry = useSyncExternalStore(subscribe, () => (key ? cache.get(key) : undefined), () => undefined)
    useEffect(() => {
      if (key) load(key)
    }, [key])
    const retry = useCallback(() => {
      if (key) load(key, true)
    }, [key])
    return { entry, retry }
  }

  return { useResource }
}

/**
 * Загрузчик, зависящий от выбранной базы (lib/active-base.ts): база — первый аргумент ключа и запроса,
 * компоненты передают только свои аргументы. До гидратации база неизвестна — ничего не грузится
 * (entry undefined → скелетон), так что перед своей базой не мигают демо-данные.
 */
export function createBaseResource<A extends unknown[], T>(fetcher: (base: string, ...args: A) => Promise<T>, maxEntries = 40) {
  const inner = createResource<[string, ...A], T>((base, ...args) => fetcher(base, ...args), maxEntries)
  function useResource(args: A | null) {
    const base = useActiveBase()
    return inner.useResource(base && args ? [base, ...args] : null)
  }
  return { useResource }
}
