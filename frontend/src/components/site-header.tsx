"use client"

import { cn } from "cn"
import { Menu } from "lucide-react"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { Suspense } from "react"

import { LocaleSwitcher } from "@/components/locale-switcher"
import { Logo } from "@/components/logo"
import { StatusBadges } from "@/components/status-badges"
import { ThemeToggle } from "@/components/theme-toggle"
import { Button } from "@/components/ui/button"
import { Sheet, SheetClose, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet"
import { useI18n } from "@/i18n/provider"
import { href, isActive, NAV_ITEMS } from "@/lib/nav"
import { useShortlistCount } from "@/lib/shortlist"

type NavVariant = "desktop" | "mobile"

export function SiteHeader() {
  const { t } = useI18n()

  return (
    <header className="sticky top-0 z-40 border-b border-border/70 bg-background/80 backdrop-blur-md supports-backdrop-filter:bg-background/70">
      <div className="mx-auto flex h-16 w-full max-w-[1400px] items-center gap-3 px-4 sm:px-6 lg:px-8">
        <Logo />

        <nav aria-label={t("nav.main")} className="ml-6 hidden items-center gap-0.5 lg:flex">
          <NavLinks variant="desktop" />
        </nav>

        <div className="ml-auto flex items-center gap-2">
          <StatusBadges className="mr-1 hidden min-[1360px]:flex" />
          <LocaleSwitcher className="hidden sm:flex" />
          <ThemeToggle />
          <MobileMenu />
        </div>
      </div>
    </header>
  )
}

/** Бейджи под шапкой там, где им нет места в самой шапке (телефон, планшет, ноутбук < 1360px). */
export function StatusStrip() {
  const { t } = useI18n()
  // aside с подписью — ориентир для читалок: всё содержимое страницы лежит внутри ориентиров (правило axe region)
  return (
    <aside aria-label={t("badges.region")} className="border-b border-border/60 bg-card/60 min-[1360px]:hidden">
      <StatusBadges className="mx-auto w-full max-w-[1400px] justify-center px-4 py-2 sm:px-6 lg:px-8" />
    </aside>
  )
}

/**
 * Пункты меню с подсветкой текущего раздела. usePathname — внутри <Suspense>: на страницах с динамическим
 * сегментом (/experts/[id]) путь неизвестен при сборке, и статическая оболочка показывает меню без подсветки.
 * На статических страницах путь известен при сборке, fallback не используется.
 */
function NavLinks({ variant }: { variant: NavVariant }) {
  return (
    <Suspense fallback={<NavItems variant={variant} pathname={null} />}>
      <NavItemsWithPath variant={variant} />
    </Suspense>
  )
}

function NavItemsWithPath({ variant }: { variant: NavVariant }) {
  return <NavItems variant={variant} pathname={usePathname()} />
}

/**
 * Число экспертов в шорт-листе рядом с пунктом меню (появляется после гидратации — список в localStorage).
 * В ссылке меню число входит в её имя («Шорт-лист 2» — как видно на экране, правило label-in-name);
 * на кнопке мобильного меню оно декоративное — число уже есть в aria-label кнопки.
 */
function CountBadge({ n, className, decorative = false }: { n: number; className?: string; decorative?: boolean }) {
  return (
    <span
      aria-hidden={decorative || undefined}
      className={cn(
        "inline-grid h-5 min-w-5 place-items-center rounded-full bg-primary px-1.5 text-[11px] leading-none font-semibold text-primary-foreground tabular-nums",
        className,
      )}
    >
      {n}
    </span>
  )
}

function NavItems({ variant, pathname }: { variant: NavVariant; pathname: string | null }) {
  const { locale, t } = useI18n()
  const count = useShortlistCount()
  return NAV_ITEMS.map(({ key, path, icon: Icon }) => {
    const active = pathname !== null && isActive(pathname, locale, path)
    const badge = key === "shortlist" && count > 0
    if (variant === "desktop") {
      return (
        <Link
          key={key}
          href={href(locale, path)}
          aria-current={active ? "page" : undefined}
          className={cn(
            "inline-flex items-center gap-1.5 rounded-md px-3 py-2 text-sm font-medium whitespace-nowrap text-muted-foreground transition-colors",
            "hover:bg-muted hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
            active && "bg-brand-soft text-brand hover:bg-brand-soft hover:text-brand",
          )}
        >
          {t(`nav.${key}`)}
          {badge ? <CountBadge n={count} /> : null}
        </Link>
      )
    }
    return (
      <SheetClose asChild key={key}>
        <Link
          href={href(locale, path)}
          aria-current={active ? "page" : undefined}
          className={cn(
            "flex items-center gap-3 rounded-md px-3 py-2.5 text-[15px] font-medium transition-colors",
            "hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
            active ? "bg-brand-soft text-brand" : "text-foreground",
          )}
        >
          <Icon aria-hidden className="size-[18px] opacity-80" />
          {t(`nav.${key}`)}
          {badge ? <CountBadge n={count} className="ml-auto" /> : null}
        </Link>
      </SheetClose>
    )
  })
}

function MobileMenu() {
  const { t } = useI18n()
  const count = useShortlistCount()
  return (
    <Sheet>
      <SheetTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="relative size-9 lg:hidden"
          // видимое число на значке входит в имя кнопки — то, что видно, совпадает с тем, что произносится
          aria-label={count > 0 ? `${t("nav.openMenu")}. ${t("nav.shortlistCount", { n: count })}` : t("nav.openMenu")}
        >
          <Menu aria-hidden className="size-5" />
          {count > 0 ? <CountBadge decorative n={count} className="absolute -top-1 -right-1 h-4 min-w-4 px-1 text-[10px]" /> : null}
        </Button>
      </SheetTrigger>
      <SheetContent side="right" closeLabel={t("nav.close")} className="w-[86%] max-w-xs gap-0 p-0">
        <SheetHeader className="border-b p-4">
          <SheetTitle className="font-heading text-base font-semibold">{t("nav.menu")}</SheetTitle>
        </SheetHeader>
        <nav aria-label={t("nav.main")} className="flex flex-col gap-1 p-3">
          <NavLinks variant="mobile" />
        </nav>
        <div className="mt-auto border-t p-4">
          <p className="mb-2 text-xs font-medium text-muted-foreground">{t("locale.label")}</p>
          <LocaleSwitcher />
        </div>
      </SheetContent>
    </Sheet>
  )
}
