"use client"

import { cn } from "cn"
import { m } from "framer-motion"
import { Check, Info } from "lucide-react"
import type { ReactNode } from "react"

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { htmlLang } from "@/i18n/config"
import { useI18n } from "@/i18n/provider"
import type { MatchedSkill, QueryLang } from "@/lib/api"
import { formatNumber } from "@/lib/format"

/** Ниже этого процента совпадение считается слабым (как WEAK_MATCH в backend/main.py). */
export const WEAK_MATCH = 30

type Scored = { match_percent: number; score: number; availability_factor: number }

/**
 * Итоговый процент — тот, по которому отсортирована выдача: 100 × score = совпадение × множитель занятости.
 * Если занятость не учитывается (или эксперт свободен), итог равен совпадению. Поэтому сверху вниз проценты не растут.
 */
export function finalPercent(s: Scored, useAvailability = true): number {
  return useAvailability && s.availability_factor < 1 ? Math.round(s.score * 100) : s.match_percent
}

/**
 * Крупный итоговый процент и полоса, которая заполняется при появлении. Если занятость снизила итог,
 * вся шкала — триггер подсказки (наведение или фокус с клавиатуры): исходное совпадение и множитель.
 */
export function MatchMeter({
  final,
  raw,
  factor,
  index = 0,
  className,
}: {
  final: number
  raw: number
  /** множитель занятости; 1 — не учитывается или эксперт свободен */
  factor: number
  /** порядковый номер в выдаче — задержка анимации полосы */
  index?: number
  className?: string
}) {
  const { t, locale } = useI18n()
  const weak = final < WEAK_MATCH
  const adjusted = factor < 1
  const vars = { final, raw, factor: formatNumber(locale, factor, 2) }

  const meter = (
    <div
      tabIndex={adjusted ? 0 : undefined}
      className={cn(
        "flex items-center gap-4 sm:w-44 sm:flex-col sm:items-end sm:gap-2",
        adjusted && "cursor-help rounded-md outline-none focus-visible:ring-3 focus-visible:ring-ring/50 sm:-m-1.5 sm:p-1.5",
        className,
      )}
    >
      <p className="shrink-0 font-heading leading-none sm:text-right">
        <span className="sr-only">{t(adjusted ? "results.matchLabelAdjusted" : "results.matchLabel", vars)}</span>
        <span aria-hidden className={cn("text-[2.5rem] font-extrabold tracking-tight tabular-nums", weak ? "text-muted-foreground" : "text-foreground")}>
          {final}
        </span>
        <span aria-hidden className="ml-0.5 text-lg font-bold text-muted-foreground">
          %
        </span>
        <span aria-hidden className="mt-1 block font-sans text-xs font-medium text-muted-foreground">
          {t("results.match")}
        </span>
      </p>
      <div aria-hidden className="flex min-w-0 flex-1 flex-col gap-1.5 sm:w-full sm:flex-none">
        <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
          <m.div
            className={cn("h-full w-full origin-left rounded-full", weak ? "bg-muted-foreground/45" : "bg-primary")}
            initial={{ scaleX: 0 }}
            animate={{ scaleX: Math.max(final, 2) / 100 }}
            transition={{ duration: 0.8, delay: 0.15 + index * 0.08, ease: [0.22, 1, 0.36, 1] }}
          />
        </div>
        {adjusted ? (
          <span className="inline-flex items-center gap-1 self-start text-xs text-muted-foreground sm:self-end">
            {t("results.adjusted")}
            <Info className="size-3" />
          </span>
        ) : null}
      </div>
    </div>
  )

  if (!adjusted) return meter
  return (
    <Tooltip>
      <TooltipTrigger asChild>{meter}</TooltipTrigger>
      <TooltipContent side="bottom" sideOffset={8} className="max-w-64">
        {t("results.adjustedHint", vars)}
      </TooltipContent>
    </Tooltip>
  )
}

const QUOTE = /«([^«»]+)»|“([^“”]+)”/g

/** Обоснование: цитаты в «…» — дословно из профиля или запроса; совпавшие навыки подсвечены, слова запроса выделены. */
export function ReasonList({
  reasons,
  matchedSkills,
  matchedRequirements,
  lang,
  className,
}: {
  reasons: string[]
  matchedSkills: MatchedSkill[]
  matchedRequirements: string[]
  /** язык запроса: на нём написаны обоснования (атрибут lang для экранных дикторов) */
  lang: QueryLang
  className?: string
}) {
  const skills = new Set(matchedSkills.map((m) => m.skill.toLowerCase()))
  const asked = new Set([...matchedSkills.map((m) => m.query), ...matchedRequirements].map((s) => s.toLowerCase()))
  return (
    <ul lang={htmlLang[lang]} className={cn("space-y-1.5 text-[14.5px] leading-relaxed text-foreground/90", className)}>
      {reasons.map((reason, i) => (
        <li key={i} className="relative pl-4 before:absolute before:top-[0.68em] before:left-0.5 before:size-1.5 before:rounded-full before:bg-primary/55">
          {highlight(reason, skills, asked)}
        </li>
      ))}
    </ul>
  )
}

function highlight(text: string, skills: Set<string>, asked: Set<string>): ReactNode[] {
  const out: ReactNode[] = []
  let last = 0
  for (const m of text.matchAll(QUOTE)) {
    const start = m.index ?? 0
    if (start > last) out.push(text.slice(last, start))
    const inner = m[1] ?? m[2] ?? ""
    const key = inner.toLowerCase()
    if (skills.has(key)) {
      out.push(
        <mark key={start} className="rounded-[5px] bg-brand-soft px-0.75 py-px font-medium text-brand [box-decoration-break:clone]">
          {inner}
        </mark>,
      )
    } else if (asked.has(key)) {
      out.push(
        <strong key={start} className="font-semibold text-foreground">
          {m[0]}
        </strong>,
      )
    } else {
      out.push(m[0])
    }
    last = start + m[0].length
  }
  if (last < text.length) out.push(text.slice(last))
  return out
}

/** Все навыки эксперта: совпавшие с запросом — первыми, с подсказкой, через что совпали. */
export function SkillTags({ skills, matched = [], className }: { skills: string[]; matched?: MatchedSkill[]; className?: string }) {
  const { t } = useI18n()
  const groups = new Map<string, { skill: string; via: MatchedSkill[] }>()
  for (const m of matched) {
    const key = m.skill.toLowerCase()
    const g = groups.get(key) ?? { skill: m.skill, via: [] }
    g.via.push(m)
    groups.set(key, g)
  }
  const rest = skills.filter((s) => !groups.has(s.toLowerCase()))

  return (
    <ul aria-label={t("results.skillsLabel")} className={cn("flex flex-wrap gap-1.5", className)}>
      {[...groups.values()].map(({ skill, via }) => {
        const hints = via.map((m) => t("results.viaHint", { query: m.query, via: t(`results.via.${m.via}`) }))
        return (
          <li key={skill}>
            <Tooltip>
              <TooltipTrigger asChild>
                <span
                  tabIndex={0}
                  className="inline-flex items-center gap-1 rounded-full border border-primary/25 bg-brand-soft px-2.5 py-1 text-xs font-semibold text-brand focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
                >
                  <Check aria-hidden className="size-3" />
                  {skill}
                  <span className="sr-only">. {hints.join(". ")}</span>
                </span>
              </TooltipTrigger>
              <TooltipContent sideOffset={6} className="max-w-72">
                {hints.map((h) => (
                  <p key={h}>{h}</p>
                ))}
              </TooltipContent>
            </Tooltip>
          </li>
        )
      })}
      {rest.map((skill) => (
        <li key={skill} className="rounded-full border border-border bg-muted/50 px-2.5 py-1 text-xs text-muted-foreground">
          {skill}
        </li>
      ))}
    </ul>
  )
}
