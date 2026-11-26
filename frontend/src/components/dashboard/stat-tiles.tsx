"use client"

import type { ReactNode } from "react"

import { useI18n } from "@/i18n/provider"
import type { AvailabilityCode, StatsResponse } from "@/lib/api"
import { formatNumber, formatPercent } from "@/lib/format"

export const AVAIL_CODES: AvailabilityCode[] = ["free", "partial", "busy"]

/** Цвет метки занятости на графике (токены --viz-*, проверены валидатором dataviz в обеих темах). */
export const AVAIL_FILL: Record<AvailabilityCode, string> = {
  free: "var(--viz-free)",
  partial: "var(--viz-partial)",
  busy: "var(--viz-busy)",
}
// подпись внутри блока — только если она помещается с отступами (плитка ≥ 248 px: 16 % ≈ 40 px)
const LABEL_MIN_SHARE = 0.16
const SWATCH: Record<AvailabilityCode, string> = { free: "bg-viz-free", partial: "bg-viz-partial", busy: "bg-viz-busy" }
// текст на заливке по WCAG AA (4,5:1 для 12 px): белый на зелёном 5,5 и розовом ≥ 4,7; на янтарном белый — 3,2, тёмный — 5,8
const ON_FILL: Record<AvailabilityCode, string> = { free: "text-white", partial: "text-[#0f1222]", busy: "text-white" }

/** Плитки: экспертов, отраслей, навыков и доли занятости (высокая сегментная полоса). */
export function StatTiles({ stats }: { stats: StatsResponse }) {
  const { t, locale, industry } = useI18n()
  const top = stats.industries[0]
  return (
    <dl className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <Tile
        label={t("dashboard.tiles.experts")}
        value={formatNumber(locale, stats.experts)}
        note={t("dashboard.tiles.expertsNote", {
          cities: formatNumber(locale, stats.cities_count),
          years: formatNumber(locale, stats.avg_experience, 1),
        })}
      />
      <Tile
        label={t("dashboard.tiles.industries")}
        value={formatNumber(locale, stats.industries_count)}
        note={top ? t("dashboard.tiles.industriesNote", { name: industry(top.industry) }) : null}
      />
      <Tile
        label={t("dashboard.tiles.skills")}
        value={formatNumber(locale, stats.unique_skills)}
        note={stats.top_skills[0] ? t("dashboard.tiles.skillsNote", { skill: stats.top_skills[0].skill }) : null}
      />
      <AvailabilityTile stats={stats} />
    </dl>
  )
}

function Tile({ label, value, note, children }: { label: string; value: string; note?: ReactNode; children?: ReactNode }) {
  return (
    <div className="flex flex-col rounded-lg border border-border/80 bg-card p-5 shadow-soft">
      <dt className="text-sm font-medium text-muted-foreground">{label}</dt>
      <dd className="mt-1.5 flex flex-1 flex-col">
        <span className="font-heading text-4xl leading-none font-extrabold tracking-tight">{value}</span>
        {note ? <span className="mt-3 text-sm leading-snug text-muted-foreground">{note}</span> : null}
        {children}
      </dd>
    </div>
  )
}

/**
 * Занятость одной полосой: блоки по доле, подпись процента внутри — только если блок достаточно широк;
 * все числа есть в легенде под полосой и в её доступном имени, так что подсказка не нужна.
 */
function AvailabilityTile({ stats }: { stats: StatsResponse }) {
  const { t, locale } = useI18n()
  const parts = AVAIL_CODES.map((code) => stats.availability.find((a) => a.code === code) ?? { code, count: 0, share: 0 })
  const free = parts[0]
  const aria = t("dashboard.availability.aria", {
    free: formatPercent(locale, parts[0].share),
    partial: formatPercent(locale, parts[1].share),
    busy: formatPercent(locale, parts[2].share),
  })
  return (
    <div className="flex flex-col rounded-lg border border-border/80 bg-card p-5 shadow-soft">
      <dt className="text-sm font-medium text-muted-foreground">{t("dashboard.tiles.availability")}</dt>
      <dd className="mt-1.5">
        <p className="flex items-baseline gap-2">
          <span className="font-heading text-4xl leading-none font-extrabold tracking-tight">{formatPercent(locale, free.share)}</span>
          <span className="text-sm text-muted-foreground">{t("dashboard.tiles.freeNow")}</span>
        </p>
        <div role="img" aria-label={aria} className="mt-4 flex h-7 gap-0.5">
          {parts
            .filter((p) => p.count > 0)
            .map((p) => (
              <div
                key={p.code}
                className={`flex min-w-1 items-center rounded-[4px] pl-2 text-xs font-semibold whitespace-nowrap ${ON_FILL[p.code]}`}
                style={{ width: `${p.share * 100}%`, background: AVAIL_FILL[p.code] }}
              >
                {p.share >= LABEL_MIN_SHARE ? formatPercent(locale, p.share) : null}
              </div>
            ))}
        </div>
        <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5 text-sm">
          {parts.map((p) => (
            <li key={p.code} className="flex items-center gap-1.5">
              <span aria-hidden className={`size-2.5 rounded-[3px] ${SWATCH[p.code]}`} />
              <span className="text-muted-foreground">{t(`dashboard.availability.${p.code}`)}</span>
              <span className="font-semibold tabular-nums">{formatNumber(locale, p.count)}</span>
            </li>
          ))}
        </ul>
      </dd>
    </div>
  )
}
