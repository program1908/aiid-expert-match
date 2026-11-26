import type { Locale } from "@/i18n/config"
import type { Translate } from "@/i18n/translate"

import type { ExpertDetail } from "./api"
import { formatDate, intlLocale, plural } from "./format"
import type { ShortlistItem } from "./shortlist"

/** Строка шорт-листа: снимок из localStorage и, если загрузился, полный профиль (контакты, стаж, занятость). */
export type ExportRow = { item: ShortlistItem; detail: ExpertDetail | null }

type Ctx = { t: Translate; locale: Locale; industry: (name: string) => string }

function availabilityText(ctx: Ctx, d: ExpertDetail["expert"]): string {
  const status = ctx.t(`results.availability.${d.availability_code}`)
  return d.availability_code !== "free" && d.available_from
    ? `${status} ${ctx.t("results.until", { date: formatDate(ctx.locale, d.available_from) })}`
    : status
}

/**
 * Готовый текст для заказчика: имена, должности, почему подходит (как в выдаче, по запросу, с которого добавлен
 * эксперт) и контакты. Если у всех один запрос — он один раз в шапке. В конце — пометка о синтетических данных.
 */
export function clientText(rows: ExportRow[], ctx: Ctx): string {
  const { t, locale } = ctx
  const today = new Intl.DateTimeFormat(intlLocale[locale], { dateStyle: "long" }).format(new Date())
  // у всех, кто добавлен из выдачи, один запрос — пишем его один раз в шапке (добавленные из каталога — без запроса)
  const queries = [...new Set(rows.map((r) => r.item.query).filter(Boolean))]
  const shared = queries.length === 1 ? queries[0] : null

  const out = [t("shortlist.export.heading", { date: today })]
  if (shared) out.push(t("shortlist.export.query", { query: shared }))
  rows.forEach(({ item, detail }, i) => {
    const e = detail?.expert
    out.push("", `${i + 1}. ${item.name} — ${e?.title ?? item.title}`)
    if (e) {
      const where = [ctx.industry(e.industry), e.city].filter(Boolean).join(", ")
      out.push(`   ${where}; ${plural(t, locale, "results.years", e.experience_years)}; ${availabilityText(ctx, e)}`)
    }
    if (item.match_percent != null) {
      out.push(
        "   " +
          (item.query && !shared
            ? t("shortlist.export.matchFor", { p: item.match_percent, query: item.query })
            : t("shortlist.export.match", { p: item.match_percent })),
      )
    }
    if (item.reasons?.length) {
      out.push(`   ${t("shortlist.export.why")}`, ...item.reasons.map((r) => `   — ${r}`))
    }
    const c = e?.contacts
    const contacts = c ? [c.email, c.phone, c.telegram].filter(Boolean).join(", ") : ""
    if (contacts) out.push(`   ${t("shortlist.export.contacts")} ${contacts}`)
  })
  if (rows.some((r) => r.detail?.expert.contacts.fictional ?? true)) out.push("", t("shortlist.export.fictional"))
  return out.join("\n")
}

const CSV_COLUMNS = [
  "id", "name", "title", "industry", "city", "experience_years", "availability", "available_from", "rating",
  "skills", "languages", "email", "phone", "telegram", "query", "match_percent", "reasons", "added_at",
] as const

function csvCell(v: unknown): string {
  const s = v == null ? "" : String(v)
  return /[";\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
}

/**
 * CSV шорт-листа: UTF-8 с BOM и разделителем «;» — Excel с русской локалью открывает его сразу по колонкам.
 * Названия колонок как в data/SCHEMA.md (списки внутри ячейки — через «; »), плюс запрос, совпадение и причины.
 */
export function shortlistCsv(rows: ExportRow[]): string {
  const lines = rows.map(({ item, detail }) => {
    const e = detail?.expert
    const rec: Record<(typeof CSV_COLUMNS)[number], unknown> = {
      id: item.id,
      name: item.name,
      title: e?.title ?? item.title,
      industry: e?.industry ?? item.industry,
      city: e?.city,
      experience_years: e?.experience_years,
      availability: e?.availability,
      available_from: e?.available_from,
      rating: e?.rating,
      skills: e?.skills.join("; "),
      languages: e?.languages.join("; "),
      email: e?.contacts.email,
      phone: e?.contacts.phone,
      telegram: e?.contacts.telegram,
      query: item.query,
      match_percent: item.match_percent,
      reasons: item.reasons?.join(" | "),
      added_at: item.added_at,
    }
    return CSV_COLUMNS.map((k) => csvCell(rec[k])).join(";")
  })
  return "﻿" + [CSV_COLUMNS.join(";"), ...lines].join("\r\n") + "\r\n"
}

/** Имя файла с локальной датой (toISOString дал бы дату по UTC — в Алматы ночью это «вчера»). */
export function csvFileName(now = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, "0")
  return `shortlist-${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}.csv`
}

/** Скачать текст файлом (Blob + временная ссылка). */
export function downloadText(filename: string, text: string, mime = "text/csv;charset=utf-8") {
  const url = URL.createObjectURL(new Blob([text], { type: mime }))
  const a = document.createElement("a")
  a.href = url
  a.download = filename
  document.body.append(a)
  a.click()
  a.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
