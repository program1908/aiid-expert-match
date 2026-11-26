"use client"

import { FileSpreadsheet, TriangleAlert, Upload, X } from "lucide-react"
import Link from "next/link"
import { useEffect } from "react"

import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/provider"
import { backToDemo, dismissLost, useBaseState, verifyActiveBase } from "@/lib/active-base"
import { plural } from "@/lib/format"
import { href } from "@/lib/nav"

/**
 * Плашка под шапкой на всех страницах: выбрана своя база («Своя база: N экспертов · Вернуться к демо»)
 * или своя база пропала (сервер перезапускали) — тогда объяснение и возврат к загрузке. С демо-базой не видна.
 * При загрузке страницы выбранная база один раз сверяется с /api/health — даже там, где запросов с base нет.
 */
export function BaseBar() {
  const { t, locale } = useI18n()
  const { custom, lost } = useBaseState()

  useEffect(() => {
    if (custom) verifyActiveBase()
  }, [custom])

  if (lost && !custom) {
    return (
      <div role="alert" className="border-b border-warning/30 bg-warning-soft">
        <div className="mx-auto flex w-full max-w-[1400px] flex-col gap-2 px-4 py-2.5 text-sm sm:flex-row sm:items-center sm:gap-4 sm:px-6 lg:px-8">
          <p className="flex min-w-0 flex-1 items-start gap-2 text-foreground">
            <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-warning" />
            <span className="break-words">{t("base.lost", { name: lost.name })}</span>
          </p>
          <div className="flex shrink-0 items-center gap-2 pl-6 sm:pl-0">
            <Button asChild variant="outline" className="h-8 bg-card px-3 text-[13px]">
              <Link href={href(locale, "/dashboard")} onClick={dismissLost}>
                <Upload aria-hidden data-icon="inline-start" />
                {t("base.uploadAgain")}
              </Link>
            </Button>
            <Button type="button" variant="ghost" size="icon" className="size-8" aria-label={t("base.dismiss")} onClick={dismissLost}>
              <X aria-hidden />
            </Button>
          </div>
        </div>
      </div>
    )
  }

  if (!custom) return null

  return (
    <section aria-label={t("base.region")} className="border-b border-primary/25 bg-brand-soft">
      <div className="mx-auto flex w-full max-w-[1400px] flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2 sm:px-6 lg:px-8">
        <p className="flex min-w-0 flex-1 items-center gap-2 text-sm" title={t("base.hint")}>
          <FileSpreadsheet aria-hidden className="size-4 shrink-0 text-brand" />
          <span className="font-semibold whitespace-nowrap text-foreground">
            {t("base.custom")} {plural(t, locale, "base.experts", custom.experts)}
          </span>
          {/* имя файла — с 640 px; на телефоне строка «Своя база: N экспертов» и кнопка помещаются в одну строку */}
          <span className="hidden min-w-0 truncate text-muted-foreground sm:inline">{t("base.file", { name: custom.name })}</span>
        </p>
        <Button type="button" variant="outline" className="h-8 shrink-0 bg-card px-3 text-[13px]" onClick={backToDemo}>
          {t("base.back")}
        </Button>
      </div>
    </section>
  )
}
