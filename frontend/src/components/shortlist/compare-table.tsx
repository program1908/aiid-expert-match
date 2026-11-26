"use client"

import { cn } from "cn"
import { X } from "lucide-react"
import Link from "next/link"
import type { ReactNode } from "react"

import { AvailabilityBadge } from "@/components/availability-badge"
import { ExpertAvatar } from "@/components/expert-avatar"
import { finalPercent, SkillTags } from "@/components/search/match-details"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/provider"
import type { ExpertDetail } from "@/lib/api"
import { formatNumber, plural } from "@/lib/format"
import { expertHref } from "@/lib/nav"
import type { ShortlistItem } from "@/lib/shortlist"

export type CompareColumn = { item: ShortlistItem; detail: ExpertDetail | null | undefined }

function Best({ on, label, children }: { on: boolean; label: string; children: ReactNode }) {
  return (
    <span className={cn(on && "font-bold text-brand")}>
      {children}
      {on ? <span className="sr-only"> ({label})</span> : null}
    </span>
  )
}

/** Отметка лучших значений в строке (если сравнивать есть с чем). */
function bestOf(values: (number | null | undefined)[]): boolean[] {
  const nums = values.filter((v): v is number => v != null)
  if (nums.length < 2) return values.map(() => false)
  const max = Math.max(...nums)
  return values.map((v) => v != null && v === max)
}

/**
 * Сравнение 2–3 экспертов бок о бок: совпадение с последним запросом, отрасль, стаж, занятость, навыки,
 * город, рейтинг, языки. Лучшее значение в числовых строках выделено. На узком экране таблица прокручивается
 * по горизонтали, а колонка с названиями строк остаётся на месте.
 */
export function CompareTable({
  columns,
  query,
  useAvailability,
  onRemove,
}: {
  columns: CompareColumn[]
  query: string | null
  useAvailability: boolean
  onRemove: (id: string) => void
}) {
  const { t, locale, industry, language } = useI18n()
  const e = columns.map((c) => c.detail?.expert)
  const finals = columns.map((c) => (c.detail?.match ? finalPercent(c.detail.match, useAvailability) : null))
  const bestMatch = bestOf(finals)
  const bestExp = bestOf(e.map((x) => x?.experience_years))
  const bestRating = bestOf(e.map((x) => x?.rating))

  const cell = (i: number, render: (d: ExpertDetail) => ReactNode) => {
    const d = columns[i].detail
    if (d === undefined) return <div className="h-4 w-24 animate-pulse rounded-full bg-muted-foreground/15" />
    if (d === null) return <span className="text-muted-foreground">—</span>
    return render(d)
  }
  const bestLabel = t("shortlist.best")

  const rows: { key: string; label: string; render: (i: number) => ReactNode }[] = [
    {
      key: "match",
      label: t("shortlist.rows.match"),
      render: (i) =>
        finals[i] == null ? (
          <span className="text-muted-foreground">—</span>
        ) : (
          <div className="flex flex-col gap-1.5">
            <span className={cn("font-heading text-2xl leading-none font-extrabold tabular-nums", bestMatch[i] && "text-brand")}>
              {finals[i]}
              <span className="ml-0.5 text-sm font-bold text-muted-foreground">%</span>
              {bestMatch[i] ? <span className="sr-only"> ({t("shortlist.best")})</span> : null}
            </span>
            <span aria-hidden className="h-1.5 w-full max-w-40 overflow-hidden rounded-full bg-muted">
              <span className="block h-full rounded-full bg-primary" style={{ width: `${Math.max(finals[i] ?? 0, 2)}%` }} />
            </span>
          </div>
        ),
    },
    { key: "industry", label: t("shortlist.rows.industry"), render: (i) => cell(i, (d) => industry(d.expert.industry)) },
    {
      key: "experience",
      label: t("shortlist.rows.experience"),
      render: (i) =>
        cell(i, (d) => (
          <Best on={bestExp[i]} label={bestLabel}>
            {plural(t, locale, "results.years", d.expert.experience_years)}
          </Best>
        )),
    },
    {
      key: "availability",
      label: t("shortlist.rows.availability"),
      render: (i) => cell(i, (d) => <AvailabilityBadge code={d.expert.availability_code} availableFrom={d.expert.available_from} />),
    },
    {
      key: "skills",
      label: t("shortlist.rows.skills"),
      render: (i) => cell(i, (d) => <SkillTags skills={d.expert.skills} matched={d.match?.matched_skills} />),
    },
    { key: "city", label: t("shortlist.rows.city"), render: (i) => cell(i, (d) => d.expert.city || "—") },
    {
      key: "rating",
      label: t("shortlist.rows.rating"),
      render: (i) =>
        cell(i, (d) =>
          d.expert.rating != null ? (
            <Best on={bestRating[i]} label={bestLabel}>
              {formatNumber(locale, d.expert.rating, 1)}
            </Best>
          ) : (
            "—"
          ),
        ),
    },
    {
      key: "languages",
      label: t("shortlist.rows.languages"),
      render: (i) => cell(i, (d) => d.expert.languages.map(language).join(", ") || "—"),
    },
  ]

  return (
    <section aria-labelledby="compare-title">
      <h2 id="compare-title" className="text-xl font-bold">
        {t("shortlist.compareTitle")}
      </h2>
      <div className="relative mt-4 overflow-x-auto rounded-lg border border-border/80 bg-card shadow-soft">
        <table className="w-full min-w-180 table-fixed border-collapse text-sm">
          <colgroup>
            <col className="w-36 sm:w-44" />
            {columns.map((c) => (
              <col key={c.item.id} />
            ))}
          </colgroup>
          <thead>
            <tr className="border-b border-border/80">
              <td className="sticky left-0 z-10 bg-card" />
              {columns.map(({ item }) => (
                <th key={item.id} scope="col" className="px-4 py-4 text-left align-top font-normal">
                  {/* аватар сверху, имя и должность на всю ширину колонки — в узкой колонке ничего не наезжает */}
                  <div className="relative pr-8">
                    <ExpertAvatar initials={item.initials} color={item.avatar_color} className="size-10 rounded-md text-sm" />
                    <Link
                      href={expertHref(locale, item.id, { query, useAvailability })}
                      className="mt-2.5 block font-heading text-[15px] leading-snug font-bold hover:underline focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
                    >
                      {item.name}
                    </Link>
                    <p className="mt-0.5 text-[13px] leading-snug text-muted-foreground">{item.title}</p>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      aria-label={t("shortlist.removeFromCompare", { name: item.name })}
                      onClick={() => onRemove(item.id)}
                      className="absolute -top-1 -right-2 size-8 text-muted-foreground"
                    >
                      <X aria-hidden />
                    </Button>
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border/70">
            {rows.map((r) => (
              <tr key={r.key}>
                <th scope="row" className="sticky left-0 z-10 bg-card px-4 py-3 text-left align-top text-[13px] font-semibold text-muted-foreground">
                  {r.label}
                </th>
                {columns.map((c, i) => (
                  <td key={c.item.id} className="px-4 py-3 align-top">
                    {r.render(i)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
