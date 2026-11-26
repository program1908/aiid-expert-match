"use client"

import { createContext, useContext, useMemo, type ReactNode } from "react"

import type { Locale } from "./config"
import { createTranslator, translateIndustry, translateLanguage, type Messages, type Translate } from "./translate"

type I18nValue = {
  locale: Locale
  messages: Messages
  t: Translate
  industry: (name: string) => string
  language: (name: string) => string
}

const I18nContext = createContext<I18nValue | null>(null)

/** Словарь текущего языка приходит с сервера (корневой layout), в клиент уходит только он. */
export function I18nProvider({
  locale,
  messages,
  children,
}: {
  locale: Locale
  messages: Messages
  children: ReactNode
}) {
  const value = useMemo<I18nValue>(
    () => ({
      locale,
      messages,
      t: createTranslator(messages),
      industry: (name) => translateIndustry(messages, name),
      language: (name) => translateLanguage(messages, name),
    }),
    [locale, messages],
  )
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}

export function useI18n(): I18nValue {
  const ctx = useContext(I18nContext)
  if (!ctx) throw new Error("useI18n: нет I18nProvider выше по дереву")
  return ctx
}
