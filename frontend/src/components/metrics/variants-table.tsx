"use client"

import { cn } from "cn"
import { useId, useState } from "react"

import { SectionHead } from "@/components/dashboard/top-skills"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { useI18n } from "@/i18n/provider"
import type { MetricSetKey, MetricsReport, MetricVariant, MetricVariantKey } from "@/lib/api"
import { formatNumber } from "@/lib/format"

import { fmt, SETS } from "./shared"

const ORDER: MetricVariantKey[] = ["tfidf", "bm25", "embeddings", "hybrid_no_synonyms", "hybrid_no_model", "hybrid", "hybrid_no_availability"]

/** Таблица вариантов поиска на выбранном наборе (текущий отчёт): вклад словаря, модели, занятости. */
export function VariantsTable({ report }: { report: MetricsReport }) {
  const { t, locale } = useI18n()
  const ids = useId()
  const [set, setSet] = useState<MetricSetKey>("control")
  const variants = report.sets[set]?.variants ?? {}
  const rows = ORDER.flatMap((key) => (variants[key] ? [{ key, v: variants[key] }] : []))

  return (
    <section aria-labelledby="variants" className="flex flex-col gap-4">
      <SectionHead id="variants" title={t("metrics.variants.title")} subtitle={t("metrics.variants.subtitle")}>
        <div className="flex flex-col gap-1.5">
          <span id={`${ids}-set`} className="text-xs font-medium text-muted-foreground">
            {t("metrics.variants.setLabel")}
          </span>
          <ToggleGroup
            type="single"
            value={set}
            onValueChange={(v) => v && setSet(v as MetricSetKey)}
            aria-labelledby={`${ids}-set`}
            spacing={0}
            className="rounded-md border bg-background p-0.5"
          >
            {SETS.map((key) => (
              <ToggleGroupItem
                key={key}
                value={key}
                className="h-8 rounded-[8px]! px-3 text-sm font-medium text-muted-foreground data-[state=on]:bg-brand-soft data-[state=on]:text-brand"
              >
                {t(`metrics.sets.${key}`)}
              </ToggleGroupItem>
            ))}
          </ToggleGroup>
        </div>
      </SectionHead>

      <div tabIndex={0} role="region" aria-label={`${t("metrics.variants.title")}: ${t(`metrics.sets.${set}`)}`} className="relative overflow-x-auto rounded-lg border border-border/80 bg-card shadow-soft focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none">
        <table className="w-full min-w-[760px] text-sm">
          <caption className="sr-only">
            {t("metrics.variants.title")}: {t(`metrics.sets.${set}`)}
          </caption>
          <thead>
            <tr className="border-b text-left text-xs text-muted-foreground">
              <th scope="col" className="px-4 py-3 font-medium">
                {t("metrics.variants.variant")}
              </th>
              <th scope="col" className="px-3 py-3 text-right font-medium">
                {t("metrics.m.passed")}
              </th>
              <th scope="col" className="px-3 py-3 text-right font-medium">
                {t("metrics.m.p3")}
              </th>
              <th scope="col" className="px-3 py-3 text-right font-medium">
                {t("metrics.m.r5")}
              </th>
              <th scope="col" className="px-3 py-3 font-medium" title={t("metrics.variants.ciHint")}>
                {t("metrics.variants.ci")}
              </th>
              <th scope="col" className="px-3 py-3 text-right font-medium">
                {t("metrics.m.ndcg5")}
              </th>
              <th scope="col" className="px-4 py-3 text-right font-medium">
                {t("metrics.variants.ms")}
              </th>
            </tr>
          </thead>
          <tbody className="tabular-nums">
            {rows.map(({ key, v }) => (
              <tr key={key} className={cn("border-b border-border/60 last:border-0", key === "hybrid" && "bg-brand-soft/60")}>
                <th scope="row" className="px-4 py-2.5 text-left font-medium">
                  <span className={cn(key === "hybrid" && "font-semibold")}>{t(`metrics.variants.names.${key}`)}</span>
                  {key === "hybrid" || key === "tfidf" ? (
                    <span
                      className={cn(
                        "ml-2 inline-block rounded-full px-2 py-0.5 text-[11px] font-semibold",
                        key === "hybrid" ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground",
                      )}
                    >
                      {key === "hybrid" ? t("metrics.variants.inProduct") : t("metrics.variants.baseline")}
                    </span>
                  ) : null}
                </th>
                <td className="px-3 py-2.5 text-right font-semibold">
                  {v.passed}/{v.total}
                </td>
                <td className="px-3 py-2.5 text-right">{fmt(locale, v.p3)}</td>
                <td className="px-3 py-2.5 text-right">{fmt(locale, v.r5)}</td>
                <td className="px-3 py-2.5">
                  <MrrInterval v={v} />
                </td>
                <td className="px-3 py-2.5 text-right">{fmt(locale, v.ndcg5)}</td>
                <td className="px-4 py-2.5 text-right text-muted-foreground">{formatNumber(locale, v.avg_ms, 1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-muted-foreground">{t("metrics.variants.ciHint")}</p>
    </section>
  )
}

/** MRR с 95% интервалом: дорожка 0..1, полоса интервала и точка значения; числа — рядом текстом. */
function MrrInterval({ v }: { v: MetricVariant }) {
  const { locale } = useI18n()
  const ci = v.ci95?.mrr
  return (
    <span className="flex items-center gap-3">
      <span aria-hidden className="relative block h-3 w-28 shrink-0">
        <span className="absolute inset-x-0 top-1/2 h-1 -translate-y-1/2 rounded-full bg-viz-track" />
        {ci ? (
          <span
            className="absolute top-1/2 h-1.5 -translate-y-1/2 rounded-full bg-viz-after/35"
            style={{ left: `${ci[0] * 100}%`, width: `${Math.max(0.01, ci[1] - ci[0]) * 100}%` }}
          />
        ) : null}
        <span
          className="absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-viz-after ring-2 ring-card"
          style={{ left: `${v.mrr * 100}%` }}
        />
      </span>
      <span className="whitespace-nowrap">
        <span className="font-medium">{fmt(locale, v.mrr)}</span>
        {ci ? (
          <span className="ml-1.5 text-xs text-muted-foreground">
            {fmt(locale, ci[0])}–{fmt(locale, ci[1])}
          </span>
        ) : null}
      </span>
    </span>
  )
}
