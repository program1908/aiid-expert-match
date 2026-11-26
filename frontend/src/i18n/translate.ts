import type ru from "../../messages/ru.json"

/** Структура словаря задаётся русским файлом; kz и en обязаны её повторять (проверка в dictionaries.ts). */
export type Messages = typeof ru

type Leaves<T, P extends string = ""> = {
  [K in keyof T & string]: T[K] extends string ? `${P}${K}` : Leaves<T[K], `${P}${K}.`>
}[keyof T & string]

/** Все ключи вида "home.filters.industry" (кроме справочников отраслей и языков — они по названию из данных). */
export type MessageKey = Leaves<Omit<Messages, "industries" | "languageNames">>

export type Vars = Record<string, string | number>

export type Translate = (key: MessageKey, vars?: Vars) => string

export function createTranslator(messages: Messages): Translate {
  return (key, vars) => {
    let node: unknown = messages
    for (const part of key.split(".")) {
      node = (node as Record<string, unknown> | undefined)?.[part]
    }
    if (typeof node !== "string") return key
    if (!vars) return node
    return node.replace(/\{(\w+)\}/g, (m, name: string) => (name in vars ? String(vars[name]) : m))
  }
}

/** Отрасль из данных (по-русски) → подпись на языке интерфейса; неизвестная (своя база) — как есть. */
export function translateIndustry(messages: Messages, industry: string): string {
  return (messages.industries as Record<string, string>)[industry] ?? industry
}

/** Язык эксперта из данных («казахский») → подпись на языке интерфейса; неизвестный — как есть. */
export function translateLanguage(messages: Messages, language: string): string {
  return (messages.languageNames as Record<string, string>)[language.toLowerCase()] ?? language
}
