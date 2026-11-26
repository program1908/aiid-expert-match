"use client"

import { ExternalLink } from "lucide-react"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet"
import { useI18n } from "@/i18n/provider"
import { closeExpertSheet, EXPERT_PARAM, sheetClosedExternally, switchExpertSheet } from "@/lib/expert-sheet"
import { expertHref } from "@/lib/nav"

import { ExpertProfileView } from "./expert-profile-view"

/**
 * Профиль в выезжающей панели поверх выдачи («Подробнее»). Открытый эксперт — параметр ?expert= в адресе:
 * «Назад» закрывает панель, Esc и крестик — тоже. Внутри — тот же профиль, что на странице, и ссылка на неё.
 */
export function ExpertSheet({ query, useAvailability }: { query: string; useAvailability: boolean }) {
  const { t, locale } = useI18n()
  const id = useSearchParams().get(EXPERT_PARAM)

  // пока панель уезжает, показываем последнего эксперта, а не пустоту
  const [shownId, setShownId] = useState(id)
  if (id && id !== shownId) setShownId(id)

  useEffect(() => {
    if (!id) sheetClosedExternally()
  }, [id])

  return (
    <Sheet open={!!id} onOpenChange={(open) => (open ? undefined : closeExpertSheet())}>
      <SheetContent
        side="right"
        closeLabel={t("nav.close")}
        aria-describedby={undefined}
        className="gap-0 p-0 data-[side=right]:w-full data-[side=right]:sm:max-w-xl"
      >
        <div className="flex h-14 shrink-0 items-center border-b border-border/70 pr-14 pl-3">
          {shownId ? (
            <Button asChild variant="ghost" size="sm" className="h-8 text-[13px] text-muted-foreground">
              <Link href={expertHref(locale, shownId, { query, useAvailability })}>
                <ExternalLink aria-hidden data-icon="inline-start" />
                {t("expert.openPage")}
              </Link>
            </Button>
          ) : null}
        </div>
        {/* key: при переходе к похожему эксперту прокрутка начинается сверху */}
        <div key={shownId ?? ""} className="flex-1 overflow-y-auto px-5 py-6 sm:px-6">
          {shownId ? (
            <ExpertProfileView
              id={shownId}
              query={query}
              useAvailability={useAvailability}
              variant="sheet"
              renderName={(name) => <SheetTitle className="text-xl leading-tight font-extrabold sm:text-2xl">{name}</SheetTitle>}
              onSelectSimilar={switchExpertSheet}
            />
          ) : (
            <SheetTitle className="sr-only">{t("expert.loading")}</SheetTitle>
          )}
        </div>
      </SheetContent>
    </Sheet>
  )
}
