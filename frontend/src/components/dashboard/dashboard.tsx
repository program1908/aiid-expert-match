"use client"

import { cn } from "cn"
import { RotateCcw, ServerOff } from "lucide-react"
import { useState } from "react"

import { StateNote } from "@/components/search/result-states"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/provider"
import { useActiveBase } from "@/lib/active-base"
import { ApiError, type StatsResponse } from "@/lib/api"
import { statsResource } from "@/lib/dashboard-data"

import { AvailabilityByIndustry } from "./availability-by-industry"
import { SourceBar } from "./source-bar"
import { StatTiles } from "./stat-tiles"
import { SectionHead, TopSkillsBase, TopSkillsByIndustry } from "./top-skills"

/**
 * Дашборд выбранной базы (lib/active-base.ts — общая для всего приложения). Строка источника живёт вне ключа
 * базы: её состояние (ошибка загрузки, предупреждение «меньше 100») переживает смену базы. Пропавшую базу
 * (сервер перезапускали) объясняет плашка под шапкой — данные здесь уже демо.
 */
export function DashboardView() {
  const base = useActiveBase()
  return (
    <div className="flex flex-col gap-6">
      <SourceBar />
      {base ? <Dashboard key={base} /> : <DashboardSkeleton />}
    </div>
  )
}

function Dashboard() {
  const { t } = useI18n()
  const { entry, retry } = statsResource.useResource([])
  const stats = entry?.status === "success" ? entry.data : null
  const error = entry?.status === "error" ? entry.error : null

  return (
    <div className="flex flex-col gap-6">
      {error ? (
        <StateNote
          role="alert"
          tone="danger"
          icon={ServerOff}
          title={t("dashboard.errorTitle")}
          actions={
            <Button type="button" className="h-10 px-4" onClick={retry}>
              <RotateCcw aria-hidden data-icon="inline-start" />
              {t("dashboard.retry")}
            </Button>
          }
        >
          {error instanceof ApiError && error.status === 0 ? t("dashboard.offlineText") : error instanceof Error ? error.message : String(error)}
        </StateNote>
      ) : stats ? (
        <DashboardBody stats={stats} />
      ) : (
        <DashboardSkeleton />
      )}
    </div>
  )
}

function DashboardBody({ stats }: { stats: StatsResponse }) {
  // отрасль для «Топ-5 в отрасли»: по умолчанию самая крупная (API отдаёт отрасли по убыванию размера)
  const [picked, setPicked] = useState<string | null>(null)
  const industry = stats.industries.find((i) => i.industry === picked) ?? stats.industries[0]
  const { t } = useI18n()

  return (
    <>
      <StatTiles stats={stats} />
      <section aria-labelledby="top-skills" className="flex flex-col gap-4">
        <SectionHead id="top-skills" title={t("dashboard.skills.title")} subtitle={t("dashboard.skills.subtitle")} />
        <div className="grid gap-4 lg:grid-cols-2">
          <TopSkillsBase stats={stats} />
          {industry ? <TopSkillsByIndustry industries={stats.industries} current={industry} onPick={setPicked} /> : null}
        </div>
      </section>
      {stats.industries.length ? <AvailabilityByIndustry industries={stats.industries} /> : null}
    </>
  )
}

const pulse = "animate-pulse rounded-md bg-muted"

/** Скелетон в форме настоящей раскладки: плитки, две карточки компетенций, график. */
export function DashboardSkeleton({ withSource = false }: { withSource?: boolean }) {
  return (
    <div className="flex flex-col gap-6" aria-hidden>
      {withSource ? <div className={cn(pulse, "h-22 rounded-lg")} /> : null}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className={cn(pulse, "h-37 rounded-lg")} />
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className={cn(pulse, "h-75 rounded-lg")} />
        <div className={cn(pulse, "h-75 rounded-lg")} />
      </div>
      <div className={cn(pulse, "h-140 rounded-lg")} />
    </div>
  )
}
