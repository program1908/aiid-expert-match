"use client"

import { cn } from "cn"
import { ArrowRight, SpellCheck } from "lucide-react"

import { useI18n } from "@/i18n/provider"
import type { Requirement, Understood } from "@/lib/api"

const MAX_UNKNOWN = 5

const same = (a: string, b: string) => a.localeCompare(b, undefined, { sensitivity: "base" }) === 0

/**
 * «Поняли запрос так»: каждое требование — как оно звучало в запросе и во что разобрано
 * («кен орындарын игеру → разработка месторождений»), отрасль заказчика помечена отдельно.
 * Ниже — исправленные опечатки и слова, которых нет ни в одном профиле.
 */
export function UnderstoodStrip({ understood }: { understood: Understood }) {
  const { t } = useI18n()
  const shown = understood.requirements.filter((r) => r.kind === "concept" || r.in_base)
  const unknown = understood.requirements.filter((r) => r.kind === "term" && !r.in_base).map((r) => r.label)
  const { corrections } = understood
  if (!shown.length && !unknown.length && !corrections.length) return null

  return (
    <div className="rounded-lg border border-dashed border-border bg-card/70 px-4 py-3 text-sm sm:px-5">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:gap-3">
        <h3 className="shrink-0 pt-1 font-sans text-sm font-semibold tracking-normal">{t("results.understood")}</h3>
        {shown.length ? (
          <ul className="flex flex-wrap gap-1.5">
            {shown.map((r, i) => (
              <RequirementChip key={`${r.label}-${i}`} req={r} />
            ))}
          </ul>
        ) : null}
      </div>

      {corrections.length || unknown.length ? (
        <div className="mt-2.5 flex flex-col gap-1 text-[13px] text-muted-foreground sm:pl-0">
          {corrections.length ? (
            <p className="flex flex-wrap items-center gap-x-1.5">
              <SpellCheck aria-hidden className="size-3.5 shrink-0 text-brand" />
              <span>{t("results.typos")}:</span>
              {corrections.map((c, i) => (
                <span key={c.from} className="inline-flex items-center gap-1">
                  <s className="decoration-muted-foreground/60">{c.from}</s>
                  <ArrowRight aria-hidden className="size-3" />
                  <span className="font-medium text-foreground">{c.to}</span>
                  {i < corrections.length - 1 ? "," : null}
                </span>
              ))}
            </p>
          ) : null}
          {unknown.length ? (
            <p>
              {t("results.unknown")}: {unknown.slice(0, MAX_UNKNOWN).join(", ")}
              {unknown.length > MAX_UNKNOWN ? ` ${t("results.more", { n: unknown.length - MAX_UNKNOWN })}` : null}
            </p>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}

function RequirementChip({ req }: { req: Requirement }) {
  const { t } = useI18n()
  const concepts = req.concepts.filter((c) => !same(c, req.label))
  return (
    <li
      className={cn(
        "inline-flex max-w-full flex-wrap items-center gap-x-1 rounded-full border bg-background px-2.5 py-1 text-[13px] leading-tight",
        !req.in_base && "border-dashed text-muted-foreground",
      )}
    >
      <span className={cn(concepts.length ? "text-muted-foreground" : req.kind === "concept" ? "font-medium text-brand" : "text-foreground/85")}>
        {req.label}
      </span>
      {concepts.length ? (
        <>
          <ArrowRight aria-hidden className="size-3 text-muted-foreground/70" />
          <span className={cn("font-medium", req.in_base ? "text-brand" : "text-muted-foreground")}>{concepts.join(", ")}</span>
        </>
      ) : null}
      {req.context ? (
        <span className="ml-0.5 rounded-full bg-muted px-1.5 py-px text-[11px] text-muted-foreground">{t("results.industryTag")}</span>
      ) : null}
      {!req.in_base ? <span className="sr-only">({t("results.notInBase")})</span> : null}
    </li>
  )
}
