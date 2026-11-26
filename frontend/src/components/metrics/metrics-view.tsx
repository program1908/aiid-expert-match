"use client"

import { cn } from "cn"
import { Info, RotateCcw, ServerOff } from "lucide-react"

import { SectionHead } from "@/components/dashboard/top-skills"
import { StateNote } from "@/components/search/result-states"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/provider"
import { ApiError, type MetricsSnapshot } from "@/lib/api"
import { metricsResource } from "@/lib/dashboard-data"

import { BeforeAfter } from "./before-after"
import { fmt, RATES } from "./shared"
import { VariantsTable } from "./variants-table"
import { VersionHistory } from "./version-history"

/** Цель хакатона на контрольных (20 перефразировок). */
const CONTROL_GOAL = 15

/** /metrics: «до → после», история версий, честные пояснения, варианты, словарь метрик. Данные — из API в браузере. */
export function MetricsView() {
  const { t } = useI18n()
  const { entry, retry } = metricsResource.useResource([])

  if (entry?.status === "error") {
    const offline = entry.error instanceof ApiError && entry.error.status === 0
    return (
      <StateNote
        role="alert"
        tone="danger"
        icon={ServerOff}
        title={t("metrics.errorTitle")}
        actions={
          <Button type="button" className="h-10 px-4" onClick={retry}>
            <RotateCcw aria-hidden data-icon="inline-start" />
            {t("metrics.retry")}
          </Button>
        }
      >
        {offline ? t("metrics.offlineText") : entry.error instanceof Error ? entry.error.message : String(entry.error)}
      </StateNote>
    )
  }
  if (entry?.status !== "success") return <MetricsSkeleton />

  const { report, history } = entry.data
  return (
    <div className="flex flex-col gap-12">
      <ControlNote />
      <BeforeAfter report={report} />
      <VersionHistory snapshots={history} />
      <Honest history={history} />
      <VariantsTable report={report} />
      <Glossary />
    </div>
  )
}

/** Главная оговорка — сразу под заголовком, до любых цифр. */
function ControlNote() {
  const { t } = useI18n()
  return (
    <p className="-mt-6 flex items-start gap-2.5 rounded-lg border border-primary/25 bg-brand-soft px-4 py-3 text-sm leading-relaxed text-foreground">
      <Info aria-hidden className="mt-0.5 size-4 shrink-0 text-brand" />
      {t("metrics.honest.control")}
    </p>
  )
}

function Honest({ history }: { history: MetricsSnapshot[] }) {
  const { t, locale } = useI18n()
  const prev = history.find((s) => s.id === "v1")?.sets.control
  const cur = history.find((s) => s.id === "current")?.sets.control
  const up: string[] = []
  const down: string[] = []
  if (prev && cur) {
    for (const key of RATES) {
      const d = cur[key] - prev[key]
      const text = `${t(`metrics.m.${key}`)} ${fmt(locale, prev[key], 3)} → ${fmt(locale, cur[key], 3)}`
      if (d > 0.0005) up.push(text)
      else if (d < -0.0005) down.push(text)
    }
  }
  const none = t("metrics.honest.none")
  // главная оговорка про контрольные уже стоит над всеми цифрами (ControlNote) — здесь не повторяется
  const items = [
    t("metrics.honest.controlV1"),
    prev && cur ? t("metrics.honest.change", { up: up.join(", ") || none, down: down.join(", ") || none }) : null,
    cur
      ? t(cur.passed >= CONTROL_GOAL ? "metrics.honest.goalReached" : "metrics.honest.goal", { passed: cur.passed, total: cur.total })
      : null,
    t("metrics.honest.noise"),
    t("metrics.honest.synthetic"),
  ].filter((x): x is string => Boolean(x))

  return (
    <section aria-labelledby="honest" className="flex flex-col gap-4">
      <SectionHead id="honest" title={t("metrics.honest.title")} />
      <ul className="grid gap-3 md:grid-cols-2">
        {items.map((text, i) => (
          <li
            key={i}
            className={cn("rounded-lg border border-border/80 bg-card px-4 py-3 text-sm leading-relaxed shadow-soft", i === 0 && "md:col-span-2")}
          >
            {text}
          </li>
        ))}
      </ul>
    </section>
  )
}

function Glossary() {
  const { t } = useI18n()
  const keys = ["passed", "p3", "r5", "mrr", "ndcg5"] as const
  return (
    <section aria-labelledby="glossary" className="flex flex-col gap-4">
      <SectionHead id="glossary" title={t("metrics.glossary.title")} />
      <ul className="grid gap-x-8 gap-y-2.5 text-sm leading-relaxed text-foreground/85 md:grid-cols-2">
        {keys.map((k) => (
          <li key={k}>{t(`metrics.glossary.${k}`)}</li>
        ))}
      </ul>
    </section>
  )
}

const pulse = "animate-pulse rounded-lg bg-muted"

export function MetricsSkeleton() {
  return (
    <div className="flex flex-col gap-12" aria-hidden>
      <div className={cn(pulse, "-mt-6 h-14")} />
      <div className="grid gap-4 lg:grid-cols-3">
        {[0, 1, 2].map((i) => (
          <div key={i} className={cn(pulse, "h-80")} />
        ))}
      </div>
      <div className={cn(pulse, "h-130")} />
    </div>
  )
}
