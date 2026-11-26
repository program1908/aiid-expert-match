"use client"

import { cn } from "cn"
import { RotateCcw, ServerOff, UserX } from "lucide-react"
import Link from "next/link"
import type { ReactNode } from "react"

import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/provider"
import { ApiError } from "@/lib/api"
import { expertResource } from "@/lib/expert-data"
import { href } from "@/lib/nav"

import { ExpertProfile, type ProfileVariant } from "./expert-profile"

type Props = {
  id: string
  query: string | null
  useAvailability: boolean
  variant: ProfileVariant
  renderName: (name: string) => ReactNode
  onSelectSimilar?: (id: string) => void
}

/** Загружает профиль (с обоснованием под запрос, если он есть) и показывает его, скелетон или понятную ошибку. */
export function ExpertProfileView({ id, query, useAvailability, variant, renderName, onSelectSimilar }: Props) {
  const { t, locale } = useI18n()
  const { entry, retry } = expertResource.useResource([id, query])

  if (entry?.status === "success") {
    const { expert } = entry.data
    return (
      <>
        {/* React 19 поднимает <title> в <head> */}
        {variant === "page" ? <title>{`${expert.name} · AIID Expert Match`}</title> : null}
        <ExpertProfile
          detail={entry.data}
          variant={variant}
          query={query}
          useAvailability={useAvailability}
          renderName={renderName}
          onSelectSimilar={onSelectSimilar}
        />
      </>
    )
  }

  if (entry?.status === "error") {
    const err = entry.error
    if (err instanceof ApiError && err.status === 404) {
      return (
        <ProfileMessage icon={UserX} heading={renderName(t("expert.notFoundTitle"))}>
          <p>{t("expert.notFoundText", { id })}</p>
          <Button asChild variant="outline" className="mt-5 h-10 px-4">
            <Link href={href(locale, "/experts")}>{t("expert.toCatalog")}</Link>
          </Button>
        </ProfileMessage>
      )
    }
    const offline = err instanceof ApiError && err.status === 0
    return (
      <ProfileMessage icon={ServerOff} tone="danger" heading={renderName(offline ? t("results.offlineTitle") : t("results.errorTitle"))}>
        <p>{offline ? t("home.apiOffline") : err instanceof Error ? err.message : String(err)}</p>
        <Button type="button" className="mt-5 h-10 px-4" onClick={retry}>
          <RotateCcw aria-hidden data-icon="inline-start" />
          {t("results.retry")}
        </Button>
      </ProfileMessage>
    )
  }

  return <ProfileSkeleton variant={variant} heading={renderName(t("expert.loading"))} />
}

function ProfileMessage({
  icon: Icon,
  heading,
  tone = "neutral",
  children,
}: {
  icon: typeof UserX
  heading: ReactNode
  tone?: "neutral" | "danger"
  children: ReactNode
}) {
  return (
    <div
      role={tone === "danger" ? "alert" : undefined}
      className={cn(
        "mx-auto flex max-w-lg flex-col items-center rounded-lg border px-6 py-10 text-center text-sm text-muted-foreground shadow-soft",
        tone === "danger" ? "border-danger/30 bg-danger-soft" : "border-border/80 bg-card",
      )}
    >
      <span className={cn("mb-4 grid size-12 place-items-center rounded-md", tone === "danger" ? "bg-card text-danger" : "bg-brand-soft text-brand")}>
        <Icon aria-hidden className="size-6" />
      </span>
      <div className="mb-1.5 text-foreground">{heading}</div>
      {children}
    </div>
  )
}

const Bar = ({ className }: { className?: string }) => <div className={cn("rounded-full bg-muted-foreground/15", className)} />

/** Скелетон профиля тех же размеров; заголовок «Загружаем профиль…» нужен и экранным дикторам, и панели (Radix). */
export function ProfileSkeleton({ variant, heading }: { variant: ProfileVariant; heading?: ReactNode }) {
  const header = (
    <div className="flex gap-4 sm:gap-5">
      <div className={cn("shrink-0 rounded-[20px] bg-muted-foreground/15", variant === "sheet" ? "size-16" : "size-20")} />
      <div className="flex flex-1 flex-col gap-2.5 pt-1">
        {heading ? <div className="text-muted-foreground">{heading}</div> : <Bar className="h-7 w-64 max-w-full" />}
        <Bar className="h-4 w-48 max-w-full" />
        <Bar className="mt-1 h-4 w-80 max-w-full" />
      </div>
    </div>
  )
  const blocks = (
    <div className="flex flex-col gap-3">
      <Bar className="h-4 w-28" />
      <Bar className="h-4 w-full" />
      <Bar className="h-4 w-11/12" />
      <Bar className="h-4 w-2/3" />
      <Bar className="mt-4 h-4 w-24" />
      <div className="flex flex-wrap gap-1.5">
        {["w-24", "w-16", "w-28", "w-20", "w-32"].map((w) => (
          <Bar key={w} className={cn("h-6", w)} />
        ))}
      </div>
    </div>
  )
  const side = <div className="h-64 rounded-lg border border-border/80 bg-card" />
  return (
    <div aria-busy="true" className="animate-pulse">
      {variant === "sheet" ? (
        <div className="flex flex-col gap-7">
          {header}
          {side}
          {blocks}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-[minmax(0,1fr)_340px] lg:gap-10">
          <div className="flex flex-col gap-8">
            {header}
            {blocks}
          </div>
          {side}
        </div>
      )}
    </div>
  )
}
