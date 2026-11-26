"use client"

import type { ReactNode } from "react"

import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { useI18n } from "@/i18n/provider"
import type { IndustryStats, SkillCount, StatsResponse } from "@/lib/api"
import { formatNumber, formatPercent } from "@/lib/format"

/** Заголовок раздела дашборда/метрик: h2 + пояснение. */
export function SectionHead({ id, title, subtitle, children }: { id: string; title: string; subtitle?: string; children?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
      <div className="max-w-3xl">
        <h2 id={id} className="text-xl font-bold sm:text-2xl">
          {title}
        </h2>
        {subtitle ? <p className="mt-1 text-sm leading-relaxed text-muted-foreground">{subtitle}</p> : null}
      </div>
      {children}
    </div>
  )
}

export function TopSkillsBase({ stats }: { stats: StatsResponse }) {
  const { t } = useI18n()
  return (
    <SkillsCard title={<h3 className="text-base font-bold">{t("dashboard.skills.base")}</h3>} skills={stats.top_skills} total={stats.experts} />
  )
}

/** Топ-5 выбранной отрасли; выбор отрасли — заголовок карточки (он задаёт только эту карточку). */
export function TopSkillsByIndustry({
  industries,
  current,
  onPick,
}: {
  industries: IndustryStats[]
  current: IndustryStats
  onPick: (industry: string) => void
}) {
  const { t, industry } = useI18n()
  return (
    <SkillsCard
      title={
        <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1.5">
          <h3 className="text-base font-bold">{t("dashboard.skills.industry")}</h3>
          <Select value={current.industry} onValueChange={onPick}>
            <SelectTrigger aria-label={t("dashboard.skills.industryLabel")} className="h-9! max-w-full min-w-0 bg-background">
              <SelectValue />
            </SelectTrigger>
            <SelectContent position="popper" align="start" className="max-h-80">
              {industries.map((i) => (
                <SelectItem key={i.industry} value={i.industry}>
                  {industry(i.industry)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      }
      skills={current.top_skills}
      total={current.count}
    />
  )
}

/**
 * Ранжированные горизонтальные полосы одного цвета: длина — число экспертов (шкала своей карточки),
 * число и доля подписаны у каждой строки, поэтому подсказка не нужна.
 */
function SkillsCard({ title, skills, total }: { title: ReactNode; skills: SkillCount[]; total: number }) {
  const { t, locale } = useI18n()
  const max = Math.max(1, ...skills.map((s) => s.count))
  return (
    <section className="rounded-lg border border-border/80 bg-card p-5 shadow-soft">
      <div className="flex min-h-9 items-center">{title}</div>
      {skills.length ? (
        <ol className="mt-4 flex flex-col gap-3.5">
          {skills.map((s) => (
            <li key={s.skill}>
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span className="min-w-0 font-medium break-words">{s.skill}</span>
                <span className="shrink-0 tabular-nums" aria-hidden>
                  <span className="font-semibold">{formatNumber(locale, s.count)}</span>
                  <span className="ml-1.5 text-muted-foreground">{formatPercent(locale, s.share)}</span>
                </span>
                <span className="sr-only">{t("dashboard.skills.value", { n: s.count, total })}</span>
              </div>
              <div aria-hidden className="mt-1.5 h-2.5 rounded-r-[4px] bg-chart-1" style={{ width: `${(s.count / max) * 100}%` }} />
            </li>
          ))}
        </ol>
      ) : (
        <p className="mt-4 text-sm text-muted-foreground">{t("dashboard.skills.empty")}</p>
      )}
    </section>
  )
}
