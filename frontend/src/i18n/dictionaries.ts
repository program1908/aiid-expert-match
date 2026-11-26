import { lang } from "next/root-params"
import { notFound } from "next/navigation"

import en from "../../messages/en.json"
import kz from "../../messages/kz.json"
import ru from "../../messages/ru.json"
import { isLocale, type Locale } from "./config"
import { createTranslator, type Messages } from "./translate"

// Типизация: если в kz.json или en.json не хватает ключа, сборка падает с ошибкой TypeScript.
const dictionaries: Record<Locale, Messages> = { ru, kz, en }

export function getMessages(locale: Locale): Messages {
  return dictionaries[locale]
}

/** Текущая локаль из корневого параметра маршрута /[lang] (только в серверных компонентах). */
export async function getLocale(): Promise<Locale> {
  const value = await lang()
  if (!isLocale(value)) notFound()
  return value
}

/** Словарь и функция перевода для серверного компонента. */
export async function getI18n() {
  const locale = await getLocale()
  const messages = getMessages(locale)
  return { locale, messages, t: createTranslator(messages) }
}
