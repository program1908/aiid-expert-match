"use client"

import { cn } from "cn"
import { Database, FileSpreadsheet, LoaderCircle, TriangleAlert, Upload } from "lucide-react"
import { useRef, useState, type DragEvent } from "react"

import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/provider"
import { backToDemo, selectBase, useBaseState } from "@/lib/active-base"
import { ApiError, uploadCsv, type UploadResponse } from "@/lib/api"
import { statsResource } from "@/lib/dashboard-data"
import { formatNumber } from "@/lib/format"

const MAX_BYTES = 20 * 1024 * 1024

/**
 * Источник данных: демо-база или свой CSV (POST /api/upload-csv). Файл выбирают кнопкой или перетаскивают
 * на плашку. После загрузки база становится выбранной для всего приложения: поиск, каталог, профили,
 * шорт-лист, ассистент и эта статистика работают по ней, пока не нажать «Вернуться к демо-базе».
 */
export function SourceBar() {
  const { t, locale } = useI18n()
  const inputRef = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [drag, setDrag] = useState(false)
  const [error, setError] = useState<{ text: string; detail?: string } | null>(null)
  const [upload, setUpload] = useState<UploadResponse | null>(null)

  const { custom } = useBaseState()
  // число экспертов — из статистики выбранной базы (тот же запрос, что у плиток ниже); до ответа — из выбора
  const { entry } = statsResource.useResource([])
  const experts = entry?.status === "success" ? entry.data.experts : (custom?.experts ?? null)
  const tooFew = !!custom && upload?.base === custom.id && upload.warnings.some((w) => w.code === "too_few")

  async function send(file: File) {
    setError(null)
    if (!/\.csv$/i.test(file.name) && file.type !== "text/csv") return setError({ text: t("dashboard.source.errorType") })
    if (file.size > MAX_BYTES) return setError({ text: t("dashboard.source.errorSize") })
    setBusy(true)
    try {
      const res = await uploadCsv(file)
      setUpload(res)
      selectBase({ id: res.base, name: res.filename, experts: res.experts })
    } catch (err) {
      if (err instanceof ApiError && err.status === 0) setError({ text: t("dashboard.source.errorOffline") })
      else if (err instanceof ApiError && err.status === 413) setError({ text: t("dashboard.source.errorSize") })
      else if (err instanceof ApiError && err.status === 400) setError({ text: t("dashboard.source.errorRead"), detail: err.message })
      else setError({ text: err instanceof Error ? err.message : String(err) })
    } finally {
      setBusy(false)
    }
  }

  function onDrop(e: DragEvent) {
    e.preventDefault()
    setDrag(false)
    const file = e.dataTransfer.files[0]
    if (file && !busy) void send(file)
  }

  const Icon = custom ? FileSpreadsheet : Database

  return (
    <section
      aria-labelledby="source-title"
      onDragOver={(e) => {
        if (!e.dataTransfer.types.includes("Files")) return
        e.preventDefault()
        setDrag(true)
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setDrag(false)
      }}
      onDrop={onDrop}
      className={cn(
        "relative flex flex-col gap-4 rounded-lg border bg-card p-4 shadow-soft transition-colors sm:flex-row sm:items-start sm:p-5",
        drag ? "border-dashed border-primary bg-brand-soft" : "border-border/80",
      )}
    >
      <span className="grid size-11 shrink-0 place-items-center rounded-md bg-brand-soft text-brand">
        <Icon aria-hidden className="size-5" />
      </span>
      <div className="min-w-0 flex-1">
        <h2 id="source-title" className="text-base font-bold break-words">
          {custom ? t("dashboard.source.custom", { file: custom.name }) : t("dashboard.source.demo")}
        </h2>
        <p className="mt-0.5 min-h-5 text-sm text-foreground/80">
          {experts == null
            ? null
            : custom
              ? t("dashboard.source.customText", { n: formatNumber(locale, experts) })
              : t("dashboard.source.demoText", { n: formatNumber(locale, experts) })}
        </p>
        <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">{drag ? t("dashboard.source.dropHere") : t("dashboard.source.rules")}</p>
        <div aria-live="polite">
          {tooFew && upload ? (
            <p className="mt-2.5 flex items-start gap-1.5 text-sm text-warning">
              <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
              {t("dashboard.source.tooFew", { n: formatNumber(locale, upload.experts) })}
            </p>
          ) : null}
          {busy ? <span className="sr-only">{t("dashboard.source.uploading")}</span> : null}
        </div>
        {error ? (
          <p role="alert" className="mt-2.5 flex items-start gap-1.5 text-sm text-danger">
            <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
            <span>
              {error.text}
              {error.detail ? <span className="block text-xs text-muted-foreground">{t("dashboard.source.serverSays", { detail: error.detail })}</span> : null}
            </span>
          </p>
        ) : null}
      </div>
      <div className="flex shrink-0 flex-wrap gap-2">
        <input
          ref={inputRef}
          type="file"
          accept=".csv,text/csv"
          tabIndex={-1}
          aria-hidden
          className="sr-only"
          onChange={(e) => {
            const file = e.target.files?.[0]
            e.target.value = "" // тот же файл можно выбрать снова
            if (file) void send(file)
          }}
        />
        <Button type="button" className="h-10 px-4" disabled={busy} onClick={() => inputRef.current?.click()}>
          {busy ? <LoaderCircle aria-hidden data-icon="inline-start" className="animate-spin" /> : <Upload aria-hidden data-icon="inline-start" />}
          {busy ? t("dashboard.source.uploading") : custom ? t("dashboard.source.uploadAnother") : t("dashboard.source.upload")}
        </Button>
        {custom ? (
          <Button type="button" variant="outline" className="h-10 px-4" onClick={backToDemo}>
            {t("dashboard.source.backToDemo")}
          </Button>
        ) : null}
      </div>
    </section>
  )
}
