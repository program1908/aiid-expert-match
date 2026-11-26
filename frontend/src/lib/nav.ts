import { Bookmark, ChartColumn, Info, LayoutDashboard, Search, Users, type LucideIcon } from "lucide-react"

import type { Locale } from "@/i18n/config"

export type NavKey = "search" | "experts" | "shortlist" | "dashboard" | "metrics" | "about"

/** Разделы в шапке; подписи — nav.<key> в messages/*.json. */
export const NAV_ITEMS: { key: NavKey; path: string; icon: LucideIcon }[] = [
  { key: "search", path: "", icon: Search },
  { key: "experts", path: "/experts", icon: Users },
  { key: "shortlist", path: "/shortlist", icon: Bookmark },
  { key: "dashboard", path: "/dashboard", icon: LayoutDashboard },
  { key: "metrics", path: "/metrics", icon: ChartColumn },
  { key: "about", path: "/about", icon: Info },
]

export function href(locale: Locale, path = ""): string {
  return `/${locale}${path}`
}

/** Страница профиля; с запросом — покажет, почему эксперт подходит (avail=0 — без учёта занятости, как в выдаче). */
export function expertHref(locale: Locale, id: string, from?: { query?: string | null; useAvailability?: boolean }): string {
  const p = new URLSearchParams()
  if (from?.query) p.set("q", from.query)
  if (from?.query && from.useAvailability === false) p.set("avail", "0")
  const qs = p.toString()
  return `${href(locale, `/experts/${encodeURIComponent(id)}`)}${qs ? `?${qs}` : ""}`
}

/** Активен ли пункт: главная — только точное совпадение, остальные — по префиксу. */
export function isActive(pathname: string, locale: Locale, path: string): boolean {
  const target = href(locale, path)
  return path === "" ? pathname === target : pathname === target || pathname.startsWith(`${target}/`)
}
