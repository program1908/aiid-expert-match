"use client"

import { cn } from "cn"
import { ArrowDown, ArrowUp, ChevronRight } from "lucide-react"
import { Fragment } from "react"

import { SectionHead } from "@/components/dashboard/top-skills"
import { useI18n } from "@/i18n/provider"
import type { MetricsSnapshot, MetricVariant } from "@/lib/api"
import { formatNumber, formatStamp } from "@/lib/format"

import { fmt, RATES, SETS, signed, type RateKey } from "./shared"

type Row = { key: "passed" } | { key: RateKey }
const ROWS: Row[] = [{ key: "passed" }, ...RATES.map((key) => ({ key }))]

/**
 * История «было → стало»: гибрид в трёх сохранённых отчётах (metrics_before → metrics_v1 → metrics.json).
 * Сверху — версии с честными датами замеров (контрольные и эталоны/dev могли считаться в разное время),
 * ниже — таблица с изменением к предыдущей версии. Ничего не пересчитывается — только чтение отчётов.
 */
export function VersionHistory({ snapshots }: { snapshots: MetricsSnapshot[] }) {
  const { t } = useI18n()
  return (
    <section aria-labelledby="history" className="flex flex-col gap-4">
      <SectionHead id="history" title={t("metrics.history.title")} subtitle={t("metrics.history.subtitle")} />
      <ol className="grid gap-3 md:grid-cols-3">
        {snapshots.map((s, i) => (
          <li key={s.id} className="relative">
            <VersionCard snap={s} step={i + 1} />
            {i < snapshots.length - 1 ? (
              <ChevronRight aria-hidden className="absolute top-1/2 -right-3 z-10 hidden size-5 -translate-y-1/2 rounded-full bg-background text-muted-foreground md:block" />
            ) : null}
          </li>
        ))}
      </ol>
      <HistoryTable snapshots={snapshots} />
    </section>
  )
}

function VersionCard({ snap: s, step }: { snap: MetricsSnapshot; step: number }) {
  const { t, locale } = useI18n()
  const current = s.id === "current"
  const w = s.weights
  const weights = ["bm25", "char", "semantic"].map((k) => formatNumber(locale, w[k] ?? 0, 2).replace(/([.,]\d)0$/, "$1")).join(" / ")
  const sameTime = s.control_at === s.reference_dev_at
  return (
    <article
      className={cn(
        "flex h-full flex-col rounded-lg border bg-card p-4 shadow-soft",
        current ? "border-primary/40 ring-1 ring-primary/15" : "border-border/80",
      )}
    >
      <p className="flex items-center gap-2">
        <span
          aria-hidden
          className={cn(
            "grid size-6 place-items-center rounded-full text-xs font-bold",
            current ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground",
          )}
        >
          {step}
        </span>
        <span className="font-heading font-bold">{t(`metrics.history.${s.id}`)}</span>
      </p>
      <p className="mt-1 text-sm text-muted-foreground">{t(`metrics.history.${s.id}Text`)}</p>
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
        <dt className="text-muted-foreground">{t("metrics.history.controlAt")}</dt>
        <dd className="font-medium tabular-nums">{formatStamp(locale, s.control_at)}</dd>
        {!sameTime ? (
          <>
            <dt className="text-muted-foreground">{t("metrics.history.refDevAt")}</dt>
            <dd className="font-medium tabular-nums">{formatStamp(locale, s.reference_dev_at)}</dd>
          </>
        ) : null}
        <dt className="col-span-2 mt-1 text-muted-foreground">{t("metrics.history.weights")}</dt>
        <dd className="col-span-2 font-medium tabular-nums">{weights}</dd>
      </dl>
      <p className="mt-auto pt-3 text-xs break-all text-muted-foreground">{s.file}</p>
    </article>
  )
}

function HistoryTable({ snapshots }: { snapshots: MetricsSnapshot[] }) {
  const { t, locale } = useI18n()
  return (
    <div tabIndex={0} role="region" aria-label={t("metrics.history.table")} className="relative overflow-x-auto rounded-lg border border-border/80 bg-card shadow-soft focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none">
      <table className="w-full min-w-[560px] text-sm">
        <caption className="sr-only">{t("metrics.history.title")}</caption>
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th scope="col" className="px-4 py-3 font-medium">
              {t("metrics.history.metric")}
            </th>
            {snapshots.map((s) => (
              <th key={s.id} scope="col" className={cn("px-4 py-3 text-right font-medium", s.id === "current" && "text-foreground")}>
                {t(`metrics.history.${s.id}`)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {SETS.map((set) => {
            const total = snapshots.at(-1)?.sets[set]?.total
            return (
              <Fragment key={set}>
                <tr className="bg-muted/60">
                  <th scope="colgroup" colSpan={snapshots.length + 1} className="px-4 py-2 text-left text-[13px] font-semibold">
                    {t(`metrics.sets.${set}`)}
                    {total ? <span className="ml-1.5 font-normal text-muted-foreground">({total})</span> : null}
                  </th>
                </tr>
                {ROWS.map(({ key }) => (
                  <tr key={key} className="border-b border-border/60 last:border-0">
                    <th scope="row" className="px-4 py-2 text-left font-medium">
                      {t(`metrics.m.${key}`)}
                    </th>
                    {snapshots.map((s, i) => (
                      <Cell key={s.id} cur={s.sets[set]} prev={i ? snapshots[i - 1].sets[set] : undefined} field={key} strong={s.id === "current"} locale={locale} />
                    ))}
                  </tr>
                ))}
              </Fragment>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function Cell({
  cur,
  prev,
  field,
  strong,
  locale,
}: {
  cur: MetricVariant | undefined
  prev: MetricVariant | undefined
  field: "passed" | RateKey
  strong: boolean
  locale: Parameters<typeof fmt>[0]
}) {
  const { t } = useI18n()
  if (!cur) return <td className="px-4 py-2 text-right text-muted-foreground">—</td>
  const value = field === "passed" ? `${cur.passed}/${cur.total}` : fmt(locale, cur[field], 3)
  const d = prev ? (field === "passed" ? cur.passed - prev.passed : cur[field] - prev[field]) : null
  const digits = field === "passed" ? 0 : 3
  const shown = d == null ? null : Math.abs(d) < 0.0005 ? 0 : d
  return (
    <td className="px-4 py-2 text-right whitespace-nowrap tabular-nums">
      <span className={cn(strong && "font-semibold")}>{value}</span>
      {shown == null ? null : shown === 0 ? (
        <span className="ml-2 inline-block w-16 text-left text-xs text-muted-foreground">
          <span aria-hidden>=</span>
          <span className="sr-only">{t("metrics.history.same")}</span>
        </span>
      ) : (
        <span className={cn("ml-2 inline-flex w-16 items-center gap-0.5 text-xs font-medium", shown > 0 ? "text-success" : "text-danger")}>
          {shown > 0 ? <ArrowUp aria-hidden className="size-3" /> : <ArrowDown aria-hidden className="size-3" />}
          <span aria-hidden>{signed(locale, shown, digits)}</span>
          <span className="sr-only">
            {t(shown > 0 ? "metrics.history.up" : "metrics.history.down", { d: formatNumber(locale, Math.abs(shown), digits) })}
          </span>
        </span>
      )}
    </td>
  )
}
