"use client"

import { cn } from "cn"
import { ArrowRight, CornerDownLeft, Info, Search, ServerOff } from "lucide-react"
import { useRouter, useSearchParams } from "next/navigation"
import { useEffect, useId, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react"

import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { useI18n } from "@/i18n/provider"
import { useActiveBase } from "@/lib/active-base"
import { getCatalogMeta, type CatalogMeta } from "@/lib/api"
import { EXAMPLES } from "@/lib/examples"
import { DEFAULT_SEARCH, parseSearchState, toSearchParams, type SearchState } from "@/lib/search-state"

const ALL = "__all"

/** Читает начальное состояние из адреса (?q=…). Нужен <Suspense> выше: useSearchParams в статической странице. */
export function SearchPanelFromUrl() {
  const params = useSearchParams()
  return <SearchPanel initial={parseSearchState(params)} />
}

export function SearchPanel({ initial = DEFAULT_SEARCH }: { initial?: SearchState }) {
  const { locale, messages, t, industry: industryLabel } = useI18n()
  const router = useRouter()
  const ids = useId()
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const [query, setQuery] = useState(initial.query)
  const [industry, setIndustry] = useState<string | null>(initial.industry)
  const [k, setK] = useState<3 | 5>(initial.k)
  const [useAvailability, setUseAvailability] = useState(initial.useAvailability)
  const [meta, setMeta] = useState<CatalogMeta | null>(null)
  const [offline, setOffline] = useState(false)

  // адрес изменился не из этой формы («Назад», «Искать во всех отраслях») — подтягиваем поля из него;
  // состояние правится во время рендера (не в эффекте), без перемонтирования: фокус в поле сохраняется
  const urlKey = toSearchParams(initial).toString()
  const [syncedKey, setSyncedKey] = useState(urlKey)
  if (urlKey !== syncedKey) {
    setSyncedKey(urlKey)
    setQuery(initial.query)
    setIndustry(initial.industry)
    setK(initial.k)
    setUseAvailability(initial.useAvailability)
  }

  // сколько экспертов и какие отрасли — в выбранной базе (демо или свой CSV); смена базы — новый запрос
  const base = useActiveBase()
  // подпись «В базе N экспертов» и список отраслей не нужны для первого кадра: запрос — когда браузер свободен
  // (до ответа фильтр показывает отрасли демо-базы из словаря), первый экран не ждёт соединения с API
  useEffect(() => {
    if (!base) return
    const ctrl = new AbortController()
    const load = () =>
      getCatalogMeta(base, ctrl.signal)
        .then((m) => {
          setMeta(m)
          setOffline(false)
        })
        .catch(() => {
          if (!ctrl.signal.aborted) setOffline(true)
        })
    const idle = (window as Partial<Pick<Window, "requestIdleCallback" | "cancelIdleCallback">>).requestIdleCallback
    const id = idle ? idle(load, { timeout: 1500 }) : window.setTimeout(load, 300)
    return () => {
      ctrl.abort()
      if (idle) window.cancelIdleCallback(id)
      else window.clearTimeout(id)
    }
  }, [base])

  // отрасли из API; пока API нет — известные отрасли демо-базы из словаря
  const industries = useMemo(() => {
    const names = new Set(meta?.industries ?? Object.keys(messages.industries))
    if (industry) names.add(industry)
    return [...names].sort((a, b) => industryLabel(a).localeCompare(industryLabel(b), locale))
  }, [meta, messages, industry, industryLabel, locale])

  function submit(override?: Partial<SearchState>) {
    const state: SearchState = { query, industry, k, useAvailability, ...override }
    if (!state.query.trim()) {
      textareaRef.current?.focus()
      return
    }
    const qs = toSearchParams(state).toString()
    router.push(`/${locale}${qs ? `?${qs}` : ""}`, { scroll: false })
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    submit()
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    // Enter — искать, Shift+Enter — новая строка; во время ввода через IME Enter не перехватываем
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault()
      submit()
    }
  }

  const queryId = `${ids}-query`
  const availId = `${ids}-avail`
  const hintId = `${ids}-hint`

  return (
    <div>
      <form
        role="search"
        aria-label={t("home.queryLabel")}
        onSubmit={onSubmit}
        className="rounded-lg border border-border/80 bg-card shadow-lift transition-shadow focus-within:border-primary/40"
      >
        <label htmlFor={queryId} className="sr-only">
          {t("home.queryLabel")}
        </label>
        <div className="relative">
          <Search aria-hidden className="pointer-events-none absolute top-[18px] left-4 size-5 text-muted-foreground sm:top-5 sm:left-5" />
          <textarea
            ref={textareaRef}
            id={queryId}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder={t("home.placeholder")}
            aria-describedby={hintId}
            rows={3}
            maxLength={2000}
            enterKeyHint="search"
            className="field-sizing-content block max-h-64 min-h-28 w-full resize-none rounded-t-lg bg-transparent py-4 pr-4 pl-12 text-base leading-relaxed placeholder:text-muted-foreground/80 focus:outline-none sm:py-[18px] sm:pr-5 sm:pl-[52px] sm:text-lg"
          />
        </div>

        <div className="flex flex-col gap-3 border-t border-border/80 p-3 sm:flex-row sm:flex-wrap sm:items-center sm:gap-x-5 sm:px-4">
          <Select value={industry ?? ALL} onValueChange={(v) => setIndustry(v === ALL ? null : v)}>
            <SelectTrigger aria-label={t("home.filters.industry")} className="h-10! w-full bg-background sm:w-60">
              <SelectValue />
            </SelectTrigger>
            <SelectContent position="popper" align="start" className="max-h-80">
              <SelectItem value={ALL}>{t("home.filters.allIndustries")}</SelectItem>
              {industries.map((name) => (
                <SelectItem key={name} value={name}>
                  {industryLabel(name)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>

          <div className="flex items-center gap-2.5">
            <Switch id={availId} checked={useAvailability} onCheckedChange={setUseAvailability} />
            <Label htmlFor={availId} className="cursor-pointer text-sm font-medium">
              {t("home.filters.availability")}
            </Label>
            <Tooltip>
              <TooltipTrigger asChild>
                <button
                  type="button"
                  className="-m-1 rounded-full p-1 text-muted-foreground hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
                >
                  <Info aria-hidden className="size-4" />
                  <span className="sr-only">{t("home.filters.availabilityHint")}</span>
                </button>
              </TooltipTrigger>
              <TooltipContent sideOffset={6} className="max-w-64">
                {t("home.filters.availabilityHint")}
              </TooltipContent>
            </Tooltip>
          </div>

          <div className="flex items-center gap-2.5">
            <span id={`${ids}-count`} className="text-sm font-medium text-muted-foreground">
              {t("home.filters.count")}
            </span>
            <ToggleGroup
              type="single"
              value={String(k)}
              onValueChange={(v) => v && setK(v === "5" ? 5 : 3)}
              aria-labelledby={`${ids}-count`}
              spacing={0}
              className="rounded-md border bg-background p-0.5"
            >
              {[3, 5].map((n) => (
                <ToggleGroupItem
                  key={n}
                  value={String(n)}
                  className="h-8 rounded-[8px]! px-3 text-sm font-medium text-muted-foreground data-[state=on]:bg-brand-soft data-[state=on]:text-brand"
                >
                  {t("home.filters.countOption", { n })}
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
          </div>

          <Button type="submit" size="lg" disabled={!query.trim()} className="h-11 w-full px-5 text-[15px] font-semibold sm:ml-auto sm:w-auto">
            {t("home.submit")}
            <ArrowRight aria-hidden data-icon="inline-end" className="transition-transform group-hover/button:translate-x-0.5" />
          </Button>
        </div>
      </form>

      <div className="mt-3 flex flex-col gap-1.5 px-1 text-xs text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
        <span id={hintId} className="hidden items-center gap-1.5 sm:inline-flex">
          <CornerDownLeft aria-hidden className="size-3.5" />
          {t("home.shortcut")}
        </span>
        <span aria-live="polite" className="min-h-4">
          {offline ? (
            <span className="inline-flex items-center gap-1.5 text-danger">
              <ServerOff aria-hidden className="size-3.5 shrink-0" />
              {t("home.apiOffline")}
            </span>
          ) : meta ? (
            t("home.baseInfo", { experts: meta.total, industries: meta.industries.length })
          ) : null}
        </span>
      </div>

      <div className="mt-8 sm:mt-10 results:mt-6 sm:results:mt-6">
        <p className="text-center text-sm font-medium text-muted-foreground">{t("home.examplesLabel")}</p>
        {/* ряд примеров чуть шире панели, чтобы на десктопе все 6 помещались в одну строку */}
        <ul className="mt-3 flex flex-wrap justify-center gap-2 lg:-mx-12">
          {EXAMPLES.map(({ id, icon: Icon, query: example }) => (
            <li key={id}>
              {/* подъём при наведении и нажатие — на CSS: главной не нужен framer-motion */}
              <button
                type="button"
                onClick={() => {
                  setQuery(example)
                  submit({ query: example })
                }}
                title={example}
                lang={id === "kazakh" ? "kk" : id === "english" ? "en" : undefined}
                className={cn(
                  "inline-flex items-center gap-2 rounded-full border bg-card px-3.5 py-2 text-sm font-medium shadow-xs transition-[color,border-color,translate,scale] duration-150",
                  "hover:-translate-y-px active:scale-[0.97] motion-reduce:transition-colors motion-reduce:hover:translate-y-0 motion-reduce:active:scale-100",
                  "hover:border-primary/40 hover:text-brand focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
                )}
              >
                <Icon aria-hidden className="size-4 text-brand" />
                {t(`home.examples.${id}`)}
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}
