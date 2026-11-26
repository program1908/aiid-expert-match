"use client"

import { cn } from "cn"
import { ArrowRight } from "lucide-react"

import { SectionHead } from "@/components/dashboard/top-skills"
import { useI18n } from "@/i18n/provider"
import type { MetricSetKey, MetricsReport, MetricVariant } from "@/lib/api"

import { fmt, RATES, SETS } from "./shared"

/**
 * «До → после» по текущему отчёту: TF-IDF по словам → гибрид. Форма — гантель (один тон, два шага):
 * «до» — кольцо светлого шага, «после» — заливка основного. Оба значения подписаны в строке, подсказка не нужна.
 */
export function BeforeAfter({ report }: { report: MetricsReport }) {
  const { t } = useI18n()
  return (
    <section aria-labelledby="before-after" className="flex flex-col gap-4">
      <SectionHead id="before-after" title={t("metrics.beforeAfter.title")} subtitle={t("metrics.beforeAfter.subtitle")}>
        <Legend />
      </SectionHead>
      <div className="grid gap-4 lg:grid-cols-3">
        {SETS.map((key) => {
          const v = report.sets[key]?.variants
          return v?.tfidf && v.hybrid ? <SetCard key={key} set={key} before={v.tfidf} after={v.hybrid} /> : null
        })}
      </div>
    </section>
  )
}

function Legend() {
  const { t } = useI18n()
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-1.5 text-sm" aria-hidden>
      <li className="flex items-center gap-2">
        <span className="size-3 rounded-full border-2 border-viz-before bg-card" />
        {t("metrics.beforeAfter.before")}
      </li>
      <li className="flex items-center gap-2">
        <span className="size-3 rounded-full bg-viz-after" />
        {t("metrics.beforeAfter.after")}
      </li>
    </ul>
  )
}

function SetCard({ set, before, after }: { set: MetricSetKey; before: MetricVariant; after: MetricVariant }) {
  const { t, locale } = useI18n()
  return (
    <article
      aria-labelledby={`ba-${set}`}
      className={cn("flex flex-col rounded-lg border bg-card p-5 shadow-soft", set === "control" ? "border-primary/30" : "border-border/80")}
    >
      <h3 id={`ba-${set}`} className="text-lg font-bold">
        {t(`metrics.sets.${set}`)}
      </h3>
      {/* подпись в две строки на всех карточках — ряды «Прошли» и шкалы стоят на одной высоте */}
      <p className="text-sm text-muted-foreground lg:min-h-10">{t(`metrics.sets.${set}Hint`, { n: after.total })}</p>

      <p className="mt-4 text-sm font-medium text-muted-foreground">{t("metrics.m.passed")}</p>
      <p className="mt-1 flex items-center gap-2">
        <span className="font-heading text-xl font-bold text-muted-foreground">
          <span className="sr-only">{t("metrics.beforeAfter.before")}: </span>
          {t("metrics.beforeAfter.of", { n: before.passed, total: before.total })}
        </span>
        <ArrowRight aria-hidden className="size-4 text-muted-foreground" />
        <span className="font-heading text-3xl font-extrabold">
          <span className="sr-only">{t("metrics.beforeAfter.after")}: </span>
          {t("metrics.beforeAfter.of", { n: after.passed, total: after.total })}
        </span>
      </p>

      <ul className="mt-5 flex flex-col gap-3">
        {RATES.map((key) => (
          <li key={key} className="grid grid-cols-[3.75rem_1fr_auto] items-center gap-3 text-sm">
            <span className="font-medium">{t(`metrics.m.${key}`)}</span>
            <Dumbbell before={before[key]} after={after[key]} />
            <span className="text-right tabular-nums" aria-hidden>
              <span className="text-muted-foreground">{fmt(locale, before[key])}</span>
              <span className="mx-1 text-muted-foreground">→</span>
              <span className="font-semibold">{fmt(locale, after[key])}</span>
            </span>
            <span className="sr-only">
              {t("metrics.beforeAfter.row", { metric: t(`metrics.m.${key}`), before: fmt(locale, before[key]), after: fmt(locale, after[key]) })}
            </span>
          </li>
        ))}
      </ul>
      <div aria-hidden className="mt-1.5 grid grid-cols-[3.75rem_1fr_auto] gap-3 text-xs text-muted-foreground">
        <span />
        <span className="flex justify-between tabular-nums">
          <span>0</span>
          <span>{fmt(locale, 0.5, 1)}</span>
          <span>1</span>
        </span>
        <span className="invisible tabular-nums">0,00 → 0,00</span>
      </div>
    </article>
  )
}

/** Шкала 0..1: волосяная дорожка, отрезок изменения, кольцо «до» и точка «после» (≥ 12 px, с кольцом цвета карточки). */
function Dumbbell({ before, after }: { before: number; after: number }) {
  const lo = Math.min(before, after)
  const hi = Math.max(before, after)
  return (
    <span aria-hidden className="relative block h-4">
      <span className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2 bg-viz-track" />
      <span className="absolute top-1/2 h-0.5 -translate-y-1/2 bg-viz-after/45" style={{ left: `${lo * 100}%`, width: `${(hi - lo) * 100}%` }} />
      <span
        className="absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-viz-before bg-card"
        style={{ left: `${before * 100}%` }}
      />
      <span
        className="absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full bg-viz-after ring-2 ring-card"
        style={{ left: `${after * 100}%` }}
      />
    </span>
  )
}
