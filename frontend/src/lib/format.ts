import type { Locale } from "@/i18n/config"
import type { MessageKey, Translate } from "@/i18n/translate"

/** Локаль для Intl: казахский — kk-KZ, английский — британский порядок даты (4 Dec). */
export const intlLocale: Record<Locale, string> = { ru: "ru-RU", kz: "kk-KZ", en: "en-GB" }

const cache = new Map<string, Intl.NumberFormat | Intl.DateTimeFormat | Intl.PluralRules>()

function memo<T extends Intl.NumberFormat | Intl.DateTimeFormat | Intl.PluralRules>(key: string, make: () => T): T {
  let v = cache.get(key) as T | undefined
  if (!v) {
    v = make()
    cache.set(key, v)
  }
  return v
}

/** Число по правилам языка: 0,93 / 0.93. */
export function formatNumber(locale: Locale, n: number, digits = 0): string {
  return memo(`n|${locale}|${digits}`, () =>
    new Intl.NumberFormat(intlLocale[locale], { maximumFractionDigits: digits, minimumFractionDigits: digits }),
  ).format(n)
}

/**
 * Дата освобождения из данных (ISO, без времени). RU/EN — «4 декабря» / «4 Dec» (+ год, если не текущий);
 * KZ — 04.12.2026: месяц словом потребовал бы падежного окончания, которого Intl не даёт.
 */
export function formatDate(locale: Locale, iso: string): string {
  const d = new Date(`${iso.slice(0, 10)}T00:00:00Z`)
  if (Number.isNaN(d.getTime())) return iso
  if (locale === "kz") {
    return memo("d|kz", () => new Intl.DateTimeFormat("ru-RU", { dateStyle: "short", timeZone: "UTC" })).format(d)
  }
  const sameYear = d.getUTCFullYear() === new Date().getFullYear()
  return memo(`d|${locale}|${sameYear}`, () =>
    new Intl.DateTimeFormat(intlLocale[locale], {
      day: "numeric",
      month: locale === "en" ? "short" : "long",
      ...(sameYear ? {} : { year: "numeric" }),
      timeZone: "UTC",
    }),
  ).format(d)
}

/** Доля 0..1 → «50 %» / «50%» по правилам языка (kz — как ru: Intl для kk даёт тот же вид). */
export function formatPercent(locale: Locale, share: number, digits = 0): string {
  return memo(`pc|${locale}|${digits}`, () =>
    new Intl.NumberFormat(intlLocale[locale], { style: "percent", maximumFractionDigits: digits, minimumFractionDigits: digits }),
  ).format(share)
}

/**
 * Время отчёта evaluate.py («2026-11-20T13:31:42», местное время машины, без пояса) → «20.11.2026, 13:31» /
 * «20 Nov 2026, 13:31». Показывается как записано: без перевода в часовой пояс браузера.
 */
export function formatStamp(locale: Locale, iso: string): string {
  const d = new Date(`${iso.slice(0, 19)}Z`)
  if (Number.isNaN(d.getTime())) return iso
  return memo(`st|${locale}`, () =>
    new Intl.DateTimeFormat(locale === "en" ? "en-GB" : "ru-RU", {
      day: locale === "en" ? "numeric" : "2-digit",
      month: locale === "en" ? "short" : "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
      timeZone: "UTC",
    }),
  ).format(d)
}

type PluralBase = "results.years" | "base.experts"

/** Склонение по числу: ключи <base>.one / few / many / other (в kz и en хватает one и other). */
export function plural(t: Translate, locale: Locale, base: PluralBase, n: number): string {
  const rule = memo(`p|${locale}`, () => new Intl.PluralRules(intlLocale[locale])).select(n)
  const key = (["one", "few", "many"].includes(rule) ? `${base}.${rule}` : `${base}.other`) as MessageKey
  return t(key, { n })
}
