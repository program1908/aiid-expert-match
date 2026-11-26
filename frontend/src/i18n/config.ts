/** Языки интерфейса. Локаль — первый сегмент URL: /ru, /kz, /en (см. src/proxy.ts). */
export const locales = ["ru", "kz", "en"] as const
export type Locale = (typeof locales)[number]

export const defaultLocale: Locale = "ru"

/** Cookie с последним выбранным языком: по нему proxy решает, куда вести с «/». */
export const LOCALE_COOKIE = "aiid-locale"

/** Значение атрибута <html lang>: для казахского код ISO 639-1 — kk. */
export const htmlLang: Record<Locale, string> = { ru: "ru", kz: "kk", en: "en" }

/** Подписи в переключателе — всегда на своём языке. */
export const localeLabels: Record<Locale, { short: string; native: string }> = {
  ru: { short: "RU", native: "Русский" },
  kz: { short: "KZ", native: "Қазақша" },
  en: { short: "EN", native: "English" },
}

export function isLocale(value: string | undefined | null): value is Locale {
  return !!value && (locales as readonly string[]).includes(value)
}
