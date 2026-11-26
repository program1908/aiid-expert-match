"use client"

import { cn } from "cn"
import { Bookmark, ClipboardCopy, Download, RotateCcw, Trash2, Undo2, X } from "lucide-react"
import Link from "next/link"
import { useState } from "react"

import { ExpertAvatar } from "@/components/expert-avatar"
import { ExpertMeta } from "@/components/expert-meta"
import { finalPercent, WEAK_MATCH } from "@/components/search/match-details"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/provider"
import { useActiveBase } from "@/lib/active-base"
import type { ExpertDetail } from "@/lib/api"
import { shortlistResource } from "@/lib/expert-data"
import { useLastSearch } from "@/lib/last-search"
import { expertHref, href } from "@/lib/nav"
import { clearShortlist, removeFromShortlist, restoreShortlist, useShortlist, type ShortlistItem } from "@/lib/shortlist"
import { clientText, csvFileName, downloadText, shortlistCsv, type ExportRow } from "@/lib/shortlist-export"

import { CompareTable } from "./compare-table"

const MAX_COMPARE = 3


/**
 * Шорт-лист живёт в localStorage: на сервере его не видно — до гидратации (база ещё неизвестна) рисуем скелетон,
 * а не «список пуст». У каждой базы свой список: при смене базы содержимое монтируется заново (ключ — база),
 * чтобы профили и выбор для сравнения не смешивались между базами.
 */
export function ShortlistView() {
  const base = useActiveBase()
  return base ? <ShortlistContent key={base} /> : <ShortlistSkeleton />
}

type Status = { text: string; error?: boolean } | null

function ShortlistContent() {
  const { t, locale, industry } = useI18n()
  const items = useShortlist()
  const last = useLastSearch()
  const ids = items.map((i) => i.id)
  const query = last?.query ?? null
  const useAvailability = last?.useAvailability ?? true

  // профили всех экспертов списка под последний запрос; пока грузится новый набор — держим прошлый ответ
  const { entry, retry } = shortlistResource.useResource(ids.length ? [ids, query] : null)
  const [loaded, setLoaded] = useState<{ ids: string[]; data: (ExpertDetail | null)[] } | null>(null)
  if (entry?.status === "success" && loaded?.data !== entry.data) setLoaded({ ids, data: entry.data })
  const details = new Map<string, ExpertDetail | null>(loaded ? loaded.ids.map((id, i) => [id, loaded.data[i]] as const) : [])
  const loadError = entry?.status === "error" ? entry.error : null

  // выбор для сравнения: по умолчанию первые три
  const [picked, setPicked] = useState<string[] | null>(null)
  const selected = (picked ?? ids.slice(0, MAX_COMPARE)).filter((id) => ids.includes(id))
  function toggle(id: string) {
    setPicked(selected.includes(id) ? selected.filter((x) => x !== id) : selected.length < MAX_COMPARE ? [...selected, id] : selected)
  }

  const [status, setStatus] = useState<Status>(null)
  const [cleared, setCleared] = useState<readonly ShortlistItem[] | null>(null)

  const rows: ExportRow[] = items.map((item) => ({ item, detail: details.get(item.id) ?? null }))
  const exportReady = loaded !== null || loadError !== null

  async function copyForClient() {
    try {
      await navigator.clipboard.writeText(clientText(rows, { t, locale, industry }))
      setStatus({ text: t("shortlist.copied") })
    } catch {
      setStatus({ text: t("shortlist.copyFailed"), error: true })
    }
  }

  function downloadCsv() {
    const file = csvFileName()
    downloadText(file, shortlistCsv(rows))
    setStatus({ text: t("shortlist.downloaded", { file }) })
  }

  function clear() {
    setCleared(clearShortlist())
    setStatus(null)
  }

  function undo() {
    if (cleared) restoreShortlist(cleared)
    setCleared(null)
  }

  if (!items.length) {
    return (
      <div className="flex flex-col gap-4">
        {cleared?.length ? (
          <p role="status" className="flex flex-wrap items-center gap-3 text-sm text-muted-foreground">
            {t("shortlist.cleared")}
            <Button type="button" variant="outline" className="h-8 px-3" onClick={undo}>
              <Undo2 aria-hidden data-icon="inline-start" />
              {t("shortlist.undo")}
            </Button>
          </p>
        ) : null}
        <div className="flex flex-col items-center rounded-lg border border-border/80 bg-card px-6 py-12 text-center shadow-soft">
          <span className="grid size-12 place-items-center rounded-md bg-brand-soft text-brand">
            <Bookmark aria-hidden className="size-6" />
          </span>
          <p className="mt-4 font-heading text-lg font-bold">{t("shortlist.emptyTitle")}</p>
          <p className="mt-1.5 max-w-md text-sm text-muted-foreground">{t("shortlist.emptyText")}</p>
          <div className="mt-5 flex flex-wrap justify-center gap-2">
            <Button asChild className="h-10 px-4">
              <Link href={href(locale)}>{t("shortlist.toSearch")}</Link>
            </Button>
            <Button asChild variant="outline" className="h-10 px-4">
              <Link href={href(locale, "/experts")}>{t("shortlist.toCatalog")}</Link>
            </Button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-[15px] font-semibold">{t("shortlist.count", { n: items.length })}</p>
          <div className="flex flex-wrap gap-2">
          <Button type="button" className="h-10 px-4" disabled={!exportReady} onClick={copyForClient}>
            <ClipboardCopy aria-hidden data-icon="inline-start" />
            {t("shortlist.copyForClient")}
          </Button>
          <Button type="button" variant="outline" className="h-10 px-4" disabled={!exportReady} onClick={downloadCsv}>
            <Download aria-hidden data-icon="inline-start" />
            {t("shortlist.downloadCsv")}
          </Button>
          <Button type="button" variant="ghost" className="h-10 px-3 text-muted-foreground hover:text-danger" onClick={clear}>
            <Trash2 aria-hidden data-icon="inline-start" />
            {t("shortlist.clear")}
          </Button>
          </div>
        </div>
        <div className="flex flex-col gap-1 text-sm sm:flex-row sm:items-start sm:justify-between sm:gap-6">
          <p className="max-w-3xl text-muted-foreground">{query ? t("shortlist.basis", { query }) : t("shortlist.noBasis")}</p>
          <p aria-live="polite" className={cn("min-h-5 shrink-0", status?.error ? "text-danger" : "text-success")}>
            {status?.text}
          </p>
        </div>
      </div>

      {loadError ? (
        <div role="alert" className="-mt-2 flex flex-wrap items-center gap-3 rounded-lg border border-danger/30 bg-danger-soft px-4 py-3 text-sm">
          <span className="flex-1">{t("shortlist.detailsError")}</span>
          <Button type="button" variant="outline" className="h-8 bg-card px-3" onClick={retry}>
            <RotateCcw aria-hidden data-icon="inline-start" />
            {t("results.retry")}
          </Button>
        </div>
      ) : null}

      <section aria-label={t("shortlist.title")}>
        <p className="mb-3 text-sm text-muted-foreground">
          {selected.length >= MAX_COMPARE ? t("shortlist.compareLimit") : t("shortlist.compareHint")}
        </p>
        <ul className="flex flex-col gap-2.5">
          {items.map((item) => (
            <ShortlistRow
              key={item.id}
              item={item}
              detail={details.has(item.id) ? details.get(item.id) : undefined}
              selected={selected.includes(item.id)}
              canSelect={selected.includes(item.id) || selected.length < MAX_COMPARE}
              onToggle={() => toggle(item.id)}
              query={query}
              useAvailability={useAvailability}
            />
          ))}
        </ul>
      </section>

      {selected.length >= 2 ? (
        <CompareTable
          columns={selected.map((id) => ({ item: items.find((i) => i.id === id)!, detail: details.has(id) ? details.get(id) : undefined }))}
          query={query}
          useAvailability={useAvailability}
          onRemove={(id) => toggle(id)}
        />
      ) : null}
    </div>
  )
}

function ShortlistRow({
  item,
  detail,
  selected,
  canSelect,
  onToggle,
  query,
  useAvailability,
}: {
  item: ShortlistItem
  /** undefined — ещё грузится, null — эксперта больше нет в базе */
  detail: ExpertDetail | null | undefined
  selected: boolean
  canSelect: boolean
  onToggle: () => void
  query: string | null
  useAvailability: boolean
}) {
  const { t, locale } = useI18n()
  const percent = detail?.match ? finalPercent(detail.match, useAvailability) : null
  return (
    <li
      className={cn(
        "flex items-center gap-3 rounded-lg border bg-card p-3 shadow-soft transition-colors sm:gap-4 sm:p-4",
        selected ? "border-primary/40" : "border-border/80",
      )}
    >
      <input
        type="checkbox"
        checked={selected}
        disabled={!canSelect}
        onChange={onToggle}
        aria-label={t("shortlist.select", { name: item.name })}
        className="size-4.5 shrink-0 cursor-pointer accent-primary disabled:cursor-not-allowed disabled:opacity-40"
      />
      <ExpertAvatar initials={item.initials} color={item.avatar_color} />
      <div className="min-w-0 flex-1">
        <Link
          href={expertHref(locale, item.id, { query, useAvailability })}
          className="font-heading text-base leading-snug font-bold hover:underline focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
        >
          {item.name}
        </Link>
        <p className="truncate text-sm text-muted-foreground">{detail?.expert.title ?? item.title}</p>
        {detail ? (
          <ExpertMeta expert={detail.expert} className="mt-1.5" />
        ) : detail === null ? (
          <p className="mt-1 text-xs text-danger">{t("shortlist.missing", { id: item.id })}</p>
        ) : (
          <div className="mt-2 h-3.5 w-56 max-w-full animate-pulse rounded-full bg-muted-foreground/15" />
        )}
      </div>
      {percent != null ? (
        <p className="hidden shrink-0 text-right sm:block">
          <span className={cn("font-heading text-2xl leading-none font-extrabold tabular-nums", percent < WEAK_MATCH && "text-muted-foreground")}>
            {percent}
          </span>
          <span className="ml-0.5 text-sm font-bold text-muted-foreground">%</span>
          <span className="mt-1 block text-xs text-muted-foreground">{t("results.match")}</span>
        </p>
      ) : null}
      <Button
        type="button"
        variant="ghost"
        size="icon"
        aria-label={t("shortlist.remove", { name: item.name })}
        onClick={() => removeFromShortlist(item.id)}
        className="size-9 shrink-0 text-muted-foreground hover:bg-danger-soft hover:text-danger"
      >
        <X aria-hidden />
      </Button>
    </li>
  )
}

function ShortlistSkeleton() {
  return (
    <div aria-hidden className="flex animate-pulse flex-col gap-3">
      <div className="h-5 w-48 rounded-full bg-muted-foreground/15" />
      {[0, 1, 2].map((i) => (
        <div key={i} className="flex items-center gap-4 rounded-lg border border-border/80 bg-card p-4">
          <div className="size-12 rounded-[14px] bg-muted-foreground/15" />
          <div className="flex flex-1 flex-col gap-2">
            <div className="h-4 w-44 rounded-full bg-muted-foreground/15" />
            <div className="h-3.5 w-64 max-w-full rounded-full bg-muted-foreground/15" />
          </div>
        </div>
      ))}
    </div>
  )
}
