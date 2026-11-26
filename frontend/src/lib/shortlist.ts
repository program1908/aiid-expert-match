import { useSyncExternalStore } from "react"

import { getActiveBase, useActiveBase } from "./active-base"
import { DEMO_BASE } from "./api"

/**
 * Шорт-лист в localStorage. Ключ с версией схемы: при смене формата старые данные просто не читаются.
 * Хранится снимок карточки (кто, по какому запросу и почему подходит) — для страницы /shortlist и экспорта.
 * У каждой базы свой список: id экспертов в разных базах совпадают (E011 демо-базы ≠ E011 своего CSV).
 * Демо — прежний ключ `aiid-shortlist:v1`, своя база — `aiid-shortlist:v1:<id базы>`; id своей базы — хеш файла,
 * поэтому повторная загрузка того же CSV после перезапуска сервера возвращает и его шорт-лист.
 * Изменения из других вкладок приходят через событие storage.
 */
export type ShortlistItem = {
  id: string
  name: string
  initials: string
  avatar_color: string
  title: string
  industry: string
  /** запрос, из выдачи которого добавлен эксперт */
  query?: string
  /** итоговый процент, как на карточке (с учётом занятости) */
  match_percent?: number
  reasons?: string[]
  added_at: string
}

const PREFIX = "aiid-shortlist:v1"
const EMPTY: readonly ShortlistItem[] = []
const listeners = new Set<() => void>()
const snapshots = new Map<string, readonly ShortlistItem[]>()

const storageKey = (base: string) => (base === DEMO_BASE ? PREFIX : `${PREFIX}:${base}`)

function isItem(x: unknown): x is ShortlistItem {
  const o = x as Partial<ShortlistItem> | null
  return !!o && typeof o.id === "string" && typeof o.name === "string"
}

function read(base: string): readonly ShortlistItem[] {
  const cached = snapshots.get(base)
  if (cached) return cached
  let items: readonly ShortlistItem[]
  try {
    const raw = window.localStorage.getItem(storageKey(base))
    const parsed: unknown = raw ? JSON.parse(raw) : []
    items = Array.isArray(parsed) ? parsed.filter(isItem) : EMPTY
  } catch {
    items = EMPTY // приватный режим, битый JSON — начинаем с пустого списка
  }
  snapshots.set(base, items)
  return items
}

function write(base: string, items: readonly ShortlistItem[]) {
  snapshots.set(base, items)
  try {
    if (items.length || base === DEMO_BASE) window.localStorage.setItem(storageKey(base), JSON.stringify(items))
    else window.localStorage.removeItem(storageKey(base))
  } catch {
    // хранилище недоступно — список живёт до перезагрузки
  }
  for (const l of listeners) l()
}

function onStorage(e: StorageEvent) {
  if (!e.key?.startsWith(PREFIX)) return
  snapshots.clear()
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

/** Шорт-лист выбранной базы. До гидратации (база неизвестна) — пустой. */
export function useShortlist(): readonly ShortlistItem[] {
  const base = useActiveBase()
  return useSyncExternalStore(subscribe, () => (base ? read(base) : EMPTY), () => EMPTY)
}

/** Есть ли эксперт в шорт-листе — подписка на булево значение, карточка не перерисовывается от чужих изменений. */
export function useInShortlist(id: string): boolean {
  const base = useActiveBase()
  return useSyncExternalStore(
    subscribe,
    () => !!base && read(base).some((item) => item.id === id),
    () => false,
  )
}

/** Сколько экспертов в шорт-листе выбранной базы — для счётчика в шапке (подписка на число, а не на массив). */
export function useShortlistCount(): number {
  const base = useActiveBase()
  return useSyncExternalStore(subscribe, () => (base ? read(base).length : 0), () => 0)
}

export function toggleShortlist(item: Omit<ShortlistItem, "added_at">): boolean {
  const base = getActiveBase()
  const items = read(base)
  if (items.some((x) => x.id === item.id)) {
    write(base, items.filter((x) => x.id !== item.id))
    return false
  }
  write(base, [...items, { ...item, added_at: new Date().toISOString() }])
  return true
}

export function removeFromShortlist(id: string) {
  const base = getActiveBase()
  write(base, read(base).filter((x) => x.id !== id))
}

/** Очистить список выбранной базы; возвращает прежний — для кнопки «Вернуть». */
export function clearShortlist(): readonly ShortlistItem[] {
  const base = getActiveBase()
  const prev = read(base)
  write(base, EMPTY)
  return prev
}

export function restoreShortlist(items: readonly ShortlistItem[]) {
  write(getActiveBase(), items)
}
