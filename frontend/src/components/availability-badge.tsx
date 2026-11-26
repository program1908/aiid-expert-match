"use client"

import { cn } from "cn"

import { useI18n } from "@/i18n/provider"
import type { AvailabilityCode } from "@/lib/api"
import { formatDate } from "@/lib/format"

const TONE: Record<AvailabilityCode, string> = {
  free: "border-success/25 bg-success-soft text-success",
  partial: "border-warning/25 bg-warning-soft text-warning",
  busy: "border-danger/25 bg-danger-soft text-danger",
}

/** Занятость эксперта: цветной статус и, если известна, дата освобождения («до 4 декабря»). */
export function AvailabilityBadge({
  code,
  availableFrom,
  className,
}: {
  code: AvailabilityCode
  availableFrom: string | null
  className?: string
}) {
  const { t, locale } = useI18n()
  return (
    <span className={cn("inline-flex flex-wrap items-center gap-x-1.5 gap-y-1", className)}>
      <span className={cn("inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs font-semibold", TONE[code])}>
        <span aria-hidden className="size-1.5 rounded-full bg-current" />
        {t(`results.availability.${code}`)}
      </span>
      {code !== "free" && availableFrom ? (
        <span className="text-xs text-muted-foreground">{t("results.until", { date: formatDate(locale, availableFrom) })}</span>
      ) : null}
    </span>
  )
}
