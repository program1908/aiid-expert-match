import { useSyncExternalStore } from "react"

/**
 * Последний выполненный поиск (localStorage, ключ с версией схемы). Нужен шорт-листу: «совпадение с последним
 * запросом» в сравнении считается заново для каждого эксперта именно по нему.
 */
export type LastSearch = { query: string; useAvailability: boolean; at: string }

const STORAGE_KEY = "aiid-last-search:v1"
const listeners = new Set<() => void>()
let snapshot: LastSearch | null | undefined

function read(): LastSearch | null {
  if (snapshot !== undefined) return snapshot
  try {
    const v = JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? "null") as Partial<LastSearch> | null
    snapshot = v && typeof v.query === "string" && v.query.trim() ? { query: v.query, useAvailability: v.useAvailability !== false, at: String(v.at ?? "") } : null
  } catch {
    snapshot = null
  }
  return snapshot
}

function onStorage(e: StorageEvent) {
  if (e.key !== STORAGE_KEY) return
  snapshot = undefined
  for (const l of listeners) l()
}

function subscribe(listener: () => void) {
  if (listeners.size === 0) window.addEventListener("storage", onStorage)
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
    if (listeners.size === 0) window.removeEventListener("storage", onStorage)
  }
}

export function useLastSearch(): LastSearch | null {
  return useSyncExternalStore(subscribe, read, () => null)
}

export function saveLastSearch(query: string, useAvailability: boolean) {
  const cur = read()
  if (cur && cur.query === query && cur.useAvailability === useAvailability) return
  snapshot = { query, useAvailability, at: new Date().toISOString() }
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(snapshot))
  } catch {
    // хранилище недоступно — запомним до перезагрузки
  }
  for (const l of listeners) l()
}
