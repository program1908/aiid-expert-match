"use client"

import { ArrowLeft } from "lucide-react"
import Link from "next/link"
import { useParams, useSearchParams } from "next/navigation"

import { useI18n } from "@/i18n/provider"
import { href } from "@/lib/nav"
import { toSearchParams, DEFAULT_SEARCH } from "@/lib/search-state"

import { ExpertProfileView, ProfileSkeleton } from "./expert-profile-view"

/**
 * Страница профиля /[lang]/experts/[id]. id и ?q= известны только в браузере (динамический сегмент),
 * поэтому компонент живёт внутри <Suspense>; статическая оболочка показывает скелетон.
 */
export function ExpertPageClient() {
  const { t, locale } = useI18n()
  const { id } = useParams<{ id: string }>()
  const sp = useSearchParams()
  const query = sp.get("q")?.trim() || null
  const useAvailability = sp.get("avail") !== "0"

  const back = query
    ? { to: `${href(locale)}?${toSearchParams({ ...DEFAULT_SEARCH, query, useAvailability })}`, label: t("expert.back") }
    : { to: href(locale, "/experts"), label: t("expert.backCatalog") }

  return (
    <>
      <BackLink to={back.to} label={back.label} />
      <ExpertProfileView
        key={`${id}|${query}`}
        id={decodeURIComponent(id)}
        query={query}
        useAvailability={useAvailability}
        variant="page"
        renderName={(name) => <h1 className="text-2xl leading-tight font-extrabold sm:text-3xl">{name}</h1>}
      />
    </>
  )
}

function BackLink({ to, label }: { to: string; label: string }) {
  return (
    <Link
      href={to}
      className="mb-6 inline-flex items-center gap-1.5 rounded-md text-sm font-medium text-muted-foreground transition-colors hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
    >
      <ArrowLeft aria-hidden className="size-4" />
      {label}
    </Link>
  )
}

export function ExpertPageFallback() {
  return (
    <>
      <div className="mb-6 h-5 w-40 rounded-full bg-muted-foreground/15" />
      <ProfileSkeleton variant="page" />
    </>
  )
}
