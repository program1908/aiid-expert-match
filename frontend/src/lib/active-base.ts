import { useSyncExternalStore } from "react"

import { DEMO_BASE, getHealth, setBaseLostHandler } from "./api"

/**
 * Выбранная база для всего приложения: демо или свой CSV (POST /api/upload-csv). Хранится в localStorage —
 * общая для вкладок (профиль, открытый в новой вкладке, ищется в той же базе; id экспертов разных баз совпадают).
 * Свои базы живут в памяти сервера: после его перезапуска первый же ответ с кодом base_not_found
 * (или проверка /api/health при загрузке) возвращает к демо-базе и оставляет пояснение `lost`.
 */
export type BaseInfo = { id: string; name: string; experts: number }
export type BaseState = { custom: BaseInfo | null; lost: BaseInfo | null }

const STORAGE_KEY = "aiid-base:v1"
const listeners = new Set<() => void>()
let raw: string | null | undefined // undefined — ещё не читали
let custom: BaseInfo | null = null
let lost: BaseInfo | null = null
let state: BaseState = { custom: null, lost: null }
let checked: string | null = null // id базы, которую уже сверили с /api/health

function isInfo(x: unknown): x is BaseInfo {
  const o = x as Partial<BaseInfo> | null
  return !!o && typeof o.id === "string" && o.id !== DEMO_BASE && typeof o.name === "string" && typeof o.experts === "number"
}

function sync() {
  let next: string | null = null
  try {
    next = window.localStorage.getItem(STORAGE_KEY)
  } catch {
    next = raw ?? null // хранилище недоступно — живём в памяти вкладки
  }
  if (next === raw) return
  raw = next
  try {
    const parsed: unknown = next ? JSON.parse(next) : null
    custom = isInfo(parsed) ? parsed : null
  } catch {
    custom = null
  }
  state = { custom, lost }
}

function emit() {
  state = { custom, lost }
  for (const l of listeners) l()
}

function persist(info: BaseInfo | null) {
  raw = info ? JSON.stringify(info) : null
  custom = info
  try {
    if (info) window.localStorage.setItem(STORAGE_KEY, raw!)
    else window.localStorage.removeItem(STORAGE_KEY)
  } catch {
    // без хранилища база выбрана только в этой вкладке
  }
}

function onStorage(e: StorageEvent) {
  if (e.key !== STORAGE_KEY) return
  sync()
  for (const l of listeners) l()
}

export function subscribeBase(listener: () => void) {
  if (listeners.size === 0) window.addEventListener("storage", onStorage)
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
    if (listeners.size === 0) window.removeEventListener("storage", onStorage)
  }
}

function snapshot(): BaseState {
  sync()
  return state
}

const SERVER: BaseState = { custom: null, lost: null }

/** Состояние выбора (своя база и пропавшая база) — для плашки в шапке и дашборда. */
export function useBaseState(): BaseState {
  return useSyncExternalStore(subscribeBase, snapshot, () => SERVER)
}

/**
 * id базы для запросов. undefined — до гидратации (на сервере и в первом проходе выбор ещё неизвестен):
 * загрузчики в это время ничего не запрашивают, чтобы не мигнуть демо-данными перед своей базой.
 */
export function useActiveBase(): string | undefined {
  return useSyncExternalStore(
    subscribeBase,
    () => snapshot().custom?.id ?? DEMO_BASE,
    () => undefined,
  )
}

/** Текущая база вне React (обработчики событий, хранилища). */
export function getActiveBase(): string {
  if (typeof window === "undefined") return DEMO_BASE
  return snapshot().custom?.id ?? DEMO_BASE
}

export function selectBase(info: BaseInfo) {
  persist(info)
  lost = null
  checked = info.id
  emit()
}

export function backToDemo() {
  persist(null)
  lost = null
  emit()
}

/** Сервер не знает базу (перезапускали): назад к демо, пояснение — в плашке. */
export function markBaseLost(id: string) {
  sync()
  if (custom?.id !== id) return
  lost = custom
  persist(null)
  emit()
}

export function dismissLost() {
  lost = null
  emit()
}

// любой ответ API с кодом base_not_found для текущей своей базы
setBaseLostHandler((base) => markBaseLost(base))

/** Один раз за загрузку страницы сверить выбранную базу с сервером — даже там, где запросов с base нет. */
export function verifyActiveBase() {
  const id = getActiveBase()
  if (id === DEMO_BASE || checked === id) return
  checked = id
  getHealth().then(
    (h) => {
      if (!h.bases.some((b) => b.id === id)) markBaseLost(id)
    },
    () => {
      checked = null // сервер недоступен — проверим в следующий раз
    },
  )
}
