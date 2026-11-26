import { useSyncExternalStore } from "react"

import type { Locale } from "@/i18n/config"

import { getActiveBase, subscribeBase } from "./active-base"

import {
  askAssistant,
  getAssistantStatus,
  type AssistantExpert,
  type AssistantMode,
  type AssistantNotice,
  type AssistantOption,
} from "./api"

/**
 * Чат с ассистентом — в памяти вкладки: переживает переходы между страницами (кнопка «Подробнее» в чате),
 * сбрасывается при перезагрузке. В API уходит только текст реплик; ключа API на клиенте нет вообще.
 */
export type ChatMessage = {
  id: number
  role: "user" | "assistant"
  text: string
  experts?: AssistantExpert[]
  options?: AssistantOption[]
  mode?: AssistantMode
  notice?: AssistantNotice | null
  /** сервер не ответил — сообщение об ошибке с кнопкой «Повторить» */
  error?: boolean
}

type State = {
  open: boolean
  messages: ChatMessage[]
  pending: boolean
  /** режим из /api/assistant/status, затем — из последнего ответа */
  mode: AssistantMode | null
  model: string | null
  /** состояние офлайн-сценария (отрасль, срочность) — возвращается серверу как есть */
  offlineState: Record<string, unknown> | null
}

const HISTORY = 40
let state: State = { open: false, messages: [], pending: false, mode: null, model: null, offlineState: null }
let nextId = 1
let statusLoaded = false
const listeners = new Set<() => void>()

function set(patch: Partial<State>) {
  state = { ...state, ...patch }
  for (const l of listeners) l()
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

const SERVER: State = state

export function useAssistant(): State {
  return useSyncExternalStore(subscribe, () => state, () => SERVER)
}

export function setAssistantOpen(open: boolean) {
  set({ open })
  if (open && !statusLoaded) {
    statusLoaded = true
    getAssistantStatus().then(
      (s) => {
        if (!state.messages.some((m) => m.mode)) set({ mode: s.mode, model: s.model })
      },
      () => {
        statusLoaded = false // сервер недоступен — спросим при следующем открытии
      },
    )
  }
}

/** Отправить реплику (или нажатие кнопки офлайн-сценария: text — подпись, option — значение). */
export async function sendToAssistant(text: string, locale: Locale, option?: string) {
  const content = text.trim()
  if (!content || state.pending) return
  const userMsg: ChatMessage = { id: nextId++, role: "user", text: content }
  // кнопки прошлого ответа больше не активны
  const messages = state.messages.map((m) => (m.options ? { ...m, options: undefined } : m)).concat(userMsg)
  set({ messages, pending: true })
  await request(messages, locale, option)
}

/** Повторить последнюю реплику пользователя после ошибки сервера. */
export async function retryAssistant(locale: Locale) {
  if (state.pending) return
  const messages = state.messages.filter((m) => !m.error)
  if (messages.at(-1)?.role !== "user") return
  set({ messages, pending: true })
  await request(messages, locale)
}

// Смена базы (свой CSV, «Вернуться к демо», база пропала) — чат начинается заново: эксперты в нём из другой
// базы, а их ссылки открывали бы профиль с тем же id уже в новой базе. Ответ, пришедший после смены, отбрасывается.
let generation = 0
let chatBase: string | null = null

function onBaseChange() {
  const base = getActiveBase()
  if (chatBase === null || base === chatBase) return
  chatBase = base
  generation++
  set({ messages: [], offlineState: null, pending: false })
}

if (typeof window !== "undefined") subscribeBase(onBaseChange)

async function request(messages: ChatMessage[], locale: Locale, option?: string) {
  const gen = generation
  const base = getActiveBase()
  chatBase = base
  const history = messages
    .filter((m) => !m.error && m.text)
    .slice(-HISTORY)
    .map((m) => ({ role: m.role, content: m.text }))
  try {
    const r = await askAssistant({ messages: history, locale, option: option ?? null, state: state.offlineState, base })
    if (gen !== generation) return
    set({
      pending: false,
      mode: r.mode,
      model: r.model ?? state.model,
      offlineState: r.state,
      messages: [
        ...state.messages,
        { id: nextId++, role: "assistant", text: r.reply, experts: r.experts, options: r.options, mode: r.mode, notice: r.notice },
      ],
    })
  } catch {
    if (gen !== generation) return
    set({ pending: false, messages: [...state.messages, { id: nextId++, role: "assistant", text: "", error: true }] })
  }
}

export function resetAssistant() {
  if (state.pending) return
  set({ messages: [], offlineState: null })
}
