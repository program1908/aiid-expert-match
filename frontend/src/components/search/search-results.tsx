"use client"

import { AnimatePresence, m } from "framer-motion"
import { EyeOff, Languages, RotateCcw, SearchX, ServerOff, Timer, TriangleAlert, Undo2 } from "lucide-react"
import { useRouter } from "next/navigation"
import { useCallback, useEffect, useId, useState, type ReactNode, type RefObject } from "react"

import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/provider"
import { ApiError, sendFeedback, type SearchHit } from "@/lib/api"
import { formatNumber } from "@/lib/format"
import { saveLastSearch } from "@/lib/last-search"
import { useSearchResults } from "@/lib/search-store"
import { toSearchParams, type SearchState } from "@/lib/search-state"
import { getActiveBase } from "@/lib/active-base"
import { hideExpert, likeExpert, restoreHidden, useVotes } from "@/lib/session-votes"
import { ExpertSheet } from "@/components/expert/expert-sheet"
import { MotionScope } from "@/components/motion-scope"

import { ExpertCard, type Verdict } from "./expert-card"
import { ResultsSkeleton } from "./results-skeleton"
import { StateNote } from "./result-states"
import { UnderstoodStrip } from "./understood-strip"

const EASE = [0.22, 1, 0.36, 1] as const
const API_COMMAND = ".venv\\Scripts\\python.exe -m uvicorn backend.main:app --port 8000"

/**
 * Выдача под строкой поиска. Грузится отдельным чанком из search-results-from-url.tsx (состояние — из адреса),
 * анимации карточек — внутри MotionScope.
 */
export function SearchResults({ state, sectionRef }: { state: SearchState; sectionRef: RefObject<HTMLElement | null> }) {
  const { query, industry, k, useAvailability } = state
  const { t, locale, industry: industryLabel } = useI18n()
  const router = useRouter()
  const headingId = useId()
  const votes = useVotes(query)
  const { entry, fallback, retry } = useSearchResults({ query, industry, k, useAvailability, exclude: votes.hidden })
  const [notice, setNotice] = useState<{ text: string; error?: boolean } | null>(null)

  const onVote = useCallback(
    (hit: SearchHit, verdict: Verdict) => {
      const { id, name } = hit.expert
      if (verdict === "down") {
        hideExpert(query, id)
        setNotice({ text: t("results.hidden", { name }) })
      } else {
        likeExpert(query, id)
        setNotice({ text: t("results.thanks") })
      }
      sendFeedback({ query, expert_id: id, verdict, rank: hit.rank, match_percent: hit.match_percent, base: getActiveBase() }).catch(() =>
        setNotice({ text: t("results.feedbackFailed"), error: true }),
      )
    },
    [query, t],
  )

  function go(next: Partial<SearchState>) {
    router.push(`/${locale}?${toSearchParams({ ...state, ...next })}`, { scroll: false })
  }

  function restore() {
    restoreHidden(query)
    setNotice({ text: t("results.restored") })
  }

  const data = entry?.status === "success" ? entry.data : fallback
  const loading = !data && entry?.status !== "error"
  const hidden = votes.hidden
  const hits = data ? data.results.filter((h) => !hidden.includes(h.expert.id)) : []

  // последний выполненный поиск — для «совпадения с последним запросом» в шорт-листе
  const searched = data && data.status !== "no_words" ? query : null
  useEffect(() => {
    if (searched) saveLastSearch(searched, useAvailability)
  }, [searched, useAvailability])

  const allIndustriesButton = industry ? (
    <Button type="button" variant="outline" className="h-9 bg-card px-3.5" onClick={() => go({ industry: null })}>
      {t("results.allIndustries")}
    </Button>
  ) : null
  const restoreButton = hidden.length ? (
    <Button type="button" variant="outline" className="h-9 bg-card px-3.5" onClick={restore}>
      <Undo2 aria-hidden data-icon="inline-start" />
      {t("results.restore")}
    </Button>
  ) : null

  let body: ReactNode
  if (entry?.status === "error" && !data) {
    const { error } = entry
    const offline = error instanceof ApiError && error.status === 0
    body = (
      <StateNote
        role="alert"
        tone="danger"
        icon={ServerOff}
        title={offline ? t("results.offlineTitle") : t("results.errorTitle")}
        actions={
          <Button type="button" className="h-10 px-4" onClick={retry}>
            <RotateCcw aria-hidden data-icon="inline-start" />
            {t("results.retry")}
          </Button>
        }
      >
        {offline ? (
          <>
            {t("results.offlineText")}
            <code className="mt-2 block rounded-md bg-card px-3 py-2 text-left font-mono text-[12.5px] wrap-break-word text-foreground">
              {API_COMMAND}
            </code>
          </>
        ) : error instanceof Error ? (
          error.message
        ) : (
          String(error)
        )}
      </StateNote>
    )
  } else if (loading || !data) {
    body = <ResultsSkeleton count={k} />
  } else if (data.status === "no_words") {
    body = (
      <StateNote role="status" icon={SearchX} title={t("results.noWordsTitle")}>
        {t("results.noWordsText")}
      </StateNote>
    )
  } else {
    body = (
      <div className="flex flex-col gap-4">
        <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1.5">
          <h2 id={headingId} className="text-xl font-bold sm:text-2xl">
            {t("results.title")}
          </h2>
          <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[13px] text-muted-foreground">
            <span className="inline-flex items-center gap-1.5 font-medium text-foreground">
              <Timer aria-hidden className="size-3.5 text-brand" />
              {t("results.elapsed", { ms: formatNumber(locale, Math.max(1, Math.round(data.elapsed_ms))) })}
            </span>
            <span>{t("results.shown", { shown: hits.length, total: data.total_experts })}</span>
            <span className="inline-flex items-center gap-1.5">
              <Languages aria-hidden className="size-3.5" />
              {t("results.queryLang", { lang: t(`results.langs.${data.understood.lang}`) })}
            </span>
          </p>
        </div>

        <UnderstoodStrip understood={data.understood} />

        {hits.length === 0 ? (
          <StateNote
            role="status"
            icon={SearchX}
            title={t("results.emptyTitle")}
            actions={
              allIndustriesButton || restoreButton ? (
                <>
                  {allIndustriesButton}
                  {restoreButton}
                </>
              ) : null
            }
          >
            {industry
              ? t("results.emptyIndustry", { industry: industryLabel(industry) })
              : hidden.length
                ? t("results.emptyHidden")
                : t("results.emptyText")}
          </StateNote>
        ) : (
          <>
            {data.status === "no_strong_match" ? (
              <StateNote compact role="note" tone="warning" icon={TriangleAlert} title={t("results.weakTitle")} actions={allIndustriesButton}>
                {t("results.weakText")}
              </StateNote>
            ) : null}

            <ol aria-labelledby={headingId} className="relative flex flex-col gap-4">
              <AnimatePresence mode="popLayout" initial>
                {hits.map((hit, i) => (
                  <m.li
                    key={hit.expert.id}
                    layout="position"
                    initial={{ opacity: 0, y: 16 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, scale: 0.98, transition: { duration: 0.18 } }}
                    transition={{ duration: 0.4, delay: i * 0.07, ease: EASE, layout: { duration: 0.3, ease: EASE } }}
                  >
                    <ExpertCard
                      hit={hit}
                      query={query}
                      useAvailability={useAvailability}
                      lang={data.understood.lang}
                      index={i}
                      liked={votes.liked.includes(hit.expert.id)}
                      onVote={onVote}
                    />
                  </m.li>
                ))}
              </AnimatePresence>
            </ol>
          </>
        )}

        {hidden.length && hits.length ? (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-[13px] text-muted-foreground">
            <span className="inline-flex items-center gap-1.5">
              <EyeOff aria-hidden className="size-3.5" />
              {t("results.hiddenCount", { n: hidden.length })}
            </span>
            {restoreButton}
          </div>
        ) : null}
        {notice?.error ? <p className="text-[13px] text-danger">{notice.text}</p> : null}
      </div>
    )
  }

  const live = notice?.text ?? (loading ? t("results.loading") : data && data.status !== "no_words" ? t("results.announce", { n: hits.length }) : "")

  return (
    <MotionScope>
      <section
        ref={sectionRef}
        data-results=""
        aria-labelledby={data && data.status !== "no_words" ? headingId : undefined}
        aria-label={data && data.status !== "no_words" ? undefined : t("results.title")}
        aria-busy={loading}
        className="mt-10 scroll-mt-24 sm:mt-12"
      >
        <p aria-live="polite" className="sr-only">
          {live}
        </p>
        {body}
        <ExpertSheet query={query} useAvailability={useAvailability} />
      </section>
    </MotionScope>
  )
}
