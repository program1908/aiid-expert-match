"use client"

import { cn } from "cn"
import { ChevronLeft, ChevronRight, RotateCcw, Search, SearchX, ServerOff, Star, X } from "lucide-react"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { useId, useRef, useState } from "react"

import { ExpertAvatar } from "@/components/expert-avatar"
import { ExpertMeta } from "@/components/expert-meta"
import { StateNote } from "@/components/search/result-states"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { useI18n } from "@/i18n/provider"
import { ApiError, type AvailabilityCode, type ExpertBrief, type ExpertList, type ExpertSort } from "@/lib/api"
import { DEFAULT_CATALOG, isFiltered, parseCatalogState, SORTS, toCatalogParams, type CatalogState } from "@/lib/catalog-state"
import { catalogResource } from "@/lib/expert-data"
import { formatNumber } from "@/lib/format"
import { expertHref } from "@/lib/nav"

const ALL = "__all"
const MAX_SKILLS = 4
const AVAIL: AvailabilityCode[] = ["free", "partial", "busy"]

/**
 * Меняет адрес каталога через history (Next синхронизирует useSearchParams без запроса к серверу).
 * Текущее состояние читается из window.location — отложенный поиск не затрёт свежий фильтр.
 */
function go(next: Partial<CatalogState>, mode: "push" | "replace" = "push") {
  const cur = parseCatalogState(new URLSearchParams(window.location.search))
  const qs = toCatalogParams({ ...cur, ...next }).toString()
  const url = `${window.location.pathname}${qs ? `?${qs}` : ""}`
  if (mode === "push") window.history.pushState(null, "", url)
  else window.history.replaceState(null, "", url)
}

/** Каталог читает состояние из адреса — нужен <Suspense> выше (статическая страница). */
export function CatalogFromUrl() {
  return <Catalog state={parseCatalogState(useSearchParams())} />
}

function Catalog({ state }: { state: CatalogState }) {
  const { t, locale, messages, industry: industryLabel } = useI18n()
  const ids = useId()
  const listRef = useRef<HTMLDivElement>(null)
  const timer = useRef<number | undefined>(undefined)

  const { entry, retry } = catalogResource.useResource([state.q.trim(), state.industry, state.avail, state.sort, state.page])
  // вся база без фильтров — для подписи «экспертов в базе» (тот же ключ, что у первой страницы: один запрос)
  const { entry: baseEntry } = catalogResource.useResource(["", null, null, "id", 1])

  // пока грузится следующая страница или фильтр, показываем прошлый ответ приглушённым, а не скелетон
  const [shown, setShown] = useState<ExpertList | null>(null)
  if (entry?.status === "success" && entry.data !== shown) setShown(entry.data)
  const pending = entry?.status !== "success"

  // поле поиска: своё состояние, в адрес уходит с задержкой; «Назад» возвращает текст из адреса
  const [text, setText] = useState(state.q)
  const [syncedQ, setSyncedQ] = useState(state.q)
  if (state.q !== syncedQ) {
    setSyncedQ(state.q)
    setText(state.q)
  }

  function onText(value: string) {
    setText(value)
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => go({ q: value, page: 1 }, "replace"), 300)
  }

  function toPage(page: number) {
    go({ page })
    listRef.current?.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" })
  }

  function reset() {
    window.clearTimeout(timer.current)
    setText("")
    go(DEFAULT_CATALOG)
  }

  const base = baseEntry?.status === "success" ? baseEntry.data : null
  const industries = [...(base?.industries ?? Object.keys(messages.industries))].sort((a, b) =>
    industryLabel(a).localeCompare(industryLabel(b), locale),
  )
  const error = entry?.status === "error" && !shown ? entry.error : null
  const data = shown

  return (
    <div className="flex flex-col gap-5">
      <p className="-mt-3 min-h-5 text-[15px] text-muted-foreground">
        {base ? t("catalog.subtitle", { experts: base.total, industries: base.industries.length }) : null}
      </p>

      <div role="search" aria-label={t("catalog.searchLabel")} className="flex flex-col gap-3 rounded-lg border border-border/80 bg-card p-3 shadow-soft lg:flex-row lg:items-center">
        <div className="relative flex-1">
          <Search aria-hidden className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <label htmlFor={`${ids}-q`} className="sr-only">
            {t("catalog.searchLabel")}
          </label>
          <Input
            id={`${ids}-q`}
            type="search"
            value={text}
            onChange={(e) => onText(e.target.value)}
            placeholder={t("catalog.searchPlaceholder")}
            enterKeyHint="search"
            className="pl-9"
          />
        </div>
        <FilterSelect
          label={t("catalog.industry")}
          value={state.industry ?? ALL}
          onChange={(v) => go({ industry: v === ALL ? null : v, page: 1 })}
          options={[{ value: ALL, label: t("catalog.allIndustries") }, ...industries.map((i) => ({ value: i, label: industryLabel(i) }))]}
          className="lg:w-56"
        />
        <FilterSelect
          label={t("catalog.availability")}
          value={state.avail ?? ALL}
          onChange={(v) => go({ avail: v === ALL ? null : (v as AvailabilityCode), page: 1 })}
          options={[{ value: ALL, label: t("catalog.allAvailability") }, ...AVAIL.map((a) => ({ value: a, label: t(`results.availability.${a}`) }))]}
          className="lg:w-48"
        />
        <FilterSelect
          label={t("catalog.sort")}
          value={state.sort}
          onChange={(v) => go({ sort: v as ExpertSort, page: 1 })}
          options={SORTS.map((s) => ({ value: s, label: t(`catalog.sorts.${s}`) }))}
          className="lg:w-48"
        />
      </div>

      <div ref={listRef} className="flex min-h-9 scroll-mt-24 flex-wrap items-center justify-between gap-3">
        <p aria-live="polite" className="text-sm text-muted-foreground">
          {data && data.total ? t("catalog.shownRange", rangeVars(data)) : null}
        </p>
        {isFiltered(state) ? (
          <Button type="button" variant="ghost" className="h-9 px-3 text-muted-foreground" onClick={reset}>
            <X aria-hidden data-icon="inline-start" />
            {t("catalog.reset")}
          </Button>
        ) : null}
      </div>

      {error ? (
        <StateNote
          role="alert"
          tone="danger"
          icon={ServerOff}
          title={error instanceof ApiError && error.status === 0 ? t("results.offlineTitle") : t("results.errorTitle")}
          actions={
            <Button type="button" className="h-10 px-4" onClick={retry}>
              <RotateCcw aria-hidden data-icon="inline-start" />
              {t("results.retry")}
            </Button>
          }
        >
          {error instanceof ApiError && error.status === 0 ? t("home.apiOffline") : error instanceof Error ? error.message : String(error)}
        </StateNote>
      ) : !data ? (
        <CatalogSkeleton />
      ) : data.items.length === 0 ? (
        <StateNote
          role="status"
          icon={SearchX}
          title={t("catalog.emptyTitle")}
          actions={
            <Button type="button" variant="outline" className="h-9 bg-card px-3.5" onClick={reset}>
              {t("catalog.reset")}
            </Button>
          }
        >
          {t("catalog.emptyText")}
        </StateNote>
      ) : (
        <>
          <ul aria-busy={pending} className={cn("grid gap-4 transition-opacity sm:grid-cols-2 xl:grid-cols-3", pending && "opacity-60")}>
            {data.items.map((e) => (
              <ExpertTile key={e.id} expert={e} />
            ))}
          </ul>
          {data.pages > 1 ? <Pagination page={data.page} pages={data.pages} onPage={toPage} /> : null}
        </>
      )}
    </div>
  )
}

function rangeVars(d: ExpertList) {
  const from = (d.page - 1) * d.page_size + 1
  return { from, to: Math.min(d.total, from + d.items.length - 1), total: d.total }
}

function FilterSelect({
  label,
  value,
  onChange,
  options,
  className,
}: {
  label: string
  value: string
  onChange: (v: string) => void
  options: { value: string; label: string }[]
  className?: string
}) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger aria-label={label} className={cn("h-10! w-full bg-background", className)}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent position="popper" align="start" className="max-h-80">
        {options.map((o) => (
          <SelectItem key={o.value} value={o.value}>
            {o.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}

/** Карточка каталога: вся карточка — ссылка на профиль (растянутая ссылка на имени). */
function ExpertTile({ expert: e }: { expert: ExpertBrief }) {
  const { t, locale } = useI18n()
  const extra = e.skills.length - MAX_SKILLS
  return (
    <li className="relative flex flex-col rounded-lg border border-border/80 bg-card p-4 shadow-soft transition-colors hover:border-primary/40 has-[a:focus-visible]:ring-3 has-[a:focus-visible]:ring-ring/50 sm:p-5">
      <div className="flex gap-3.5">
        <ExpertAvatar initials={e.initials} color={e.avatar_color} />
        <div className="min-w-0 flex-1">
          <h2 className="text-base leading-snug font-bold">
            <Link href={expertHref(locale, e.id)} className="outline-none after:absolute after:inset-0 after:rounded-lg">
              {e.name}
            </Link>
          </h2>
          <p className="line-clamp-2 text-sm text-muted-foreground">{e.title}</p>
        </div>
        {e.rating != null ? (
          <span className="inline-flex h-fit shrink-0 items-center gap-1 text-[13px] font-semibold tabular-nums">
            <Star aria-hidden className="size-3.5 fill-current text-warning" />
            <span aria-hidden>{formatNumber(locale, e.rating, 1)}</span>
            <span className="sr-only">{t("expert.rating", { rating: formatNumber(locale, e.rating, 1) })}</span>
          </span>
        ) : null}
      </div>
      <ExpertMeta expert={e} className="mt-3" />
      <ul aria-label={t("results.skillsLabel")} className="mt-3 flex flex-wrap gap-1.5">
        {e.skills.slice(0, MAX_SKILLS).map((s) => (
          <li key={s} className="rounded-full border border-border bg-muted/50 px-2.5 py-1 text-xs text-muted-foreground">
            {s}
          </li>
        ))}
        {extra > 0 ? <li className="px-1 py-1 text-xs text-muted-foreground">{t("catalog.moreSkills", { n: extra })}</li> : null}
      </ul>
    </li>
  )
}

/** Номера страниц: первая, последняя и соседи текущей; пропуски — многоточием. */
function pageList(page: number, pages: number): (number | "gap")[] {
  const keep = new Set([1, pages, page - 1, page, page + 1].filter((p) => p >= 1 && p <= pages))
  const out: (number | "gap")[] = []
  let prev = 0
  for (const p of [...keep].sort((a, b) => a - b)) {
    if (p - prev > 1) out.push("gap")
    out.push(p)
    prev = p
  }
  return out
}

function Pagination({ page, pages, onPage }: { page: number; pages: number; onPage: (p: number) => void }) {
  const { t } = useI18n()
  return (
    <nav aria-label={t("catalog.pagination")} className="flex flex-wrap items-center justify-center gap-1.5 pt-2">
      <Button type="button" variant="outline" className="h-9 px-3" disabled={page <= 1} onClick={() => onPage(page - 1)}>
        <ChevronLeft aria-hidden data-icon="inline-start" />
        {t("catalog.prev")}
      </Button>
      <ul className="flex items-center gap-1">
        {pageList(page, pages).map((p, i) =>
          p === "gap" ? (
            <li key={`gap-${i}`} aria-hidden className="px-1.5 text-muted-foreground">
              …
            </li>
          ) : (
            <li key={p}>
              <Button
                type="button"
                variant={p === page ? "default" : "ghost"}
                aria-current={p === page ? "page" : undefined}
                aria-label={t("catalog.pageOf", { page: p, pages })}
                className="size-9 px-0 tabular-nums"
                onClick={() => onPage(p)}
              >
                {p}
              </Button>
            </li>
          ),
        )}
      </ul>
      <Button type="button" variant="outline" className="h-9 px-3" disabled={page >= pages} onClick={() => onPage(page + 1)}>
        {t("catalog.next")}
        <ChevronRight aria-hidden data-icon="inline-end" />
      </Button>
    </nav>
  )
}

export function CatalogSkeleton() {
  return (
    <ul aria-hidden className="grid animate-pulse gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {Array.from({ length: 6 }, (_, i) => (
        <li key={i} className="rounded-lg border border-border/80 bg-card p-4 shadow-soft sm:p-5">
          <div className="flex gap-3.5">
            <div className="size-12 shrink-0 rounded-[14px] bg-muted-foreground/15" />
            <div className="flex flex-1 flex-col gap-2 pt-1">
              <div className="h-4 w-40 rounded-full bg-muted-foreground/15" />
              <div className="h-3.5 w-52 max-w-full rounded-full bg-muted-foreground/15" />
            </div>
          </div>
          <div className="mt-4 h-3.5 w-64 max-w-full rounded-full bg-muted-foreground/15" />
          <div className="mt-4 flex gap-1.5">
            {["w-20", "w-16", "w-24"].map((w) => (
              <div key={w} className={cn("h-6 rounded-full bg-muted-foreground/15", w)} />
            ))}
          </div>
        </li>
      ))}
    </ul>
  )
}

