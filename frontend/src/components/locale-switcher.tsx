"use client"

import { cn } from "cn"
import { useRouter } from "next/navigation"

import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { htmlLang, isLocale, LOCALE_COOKIE, localeLabels, locales } from "@/i18n/config"
import { useI18n } from "@/i18n/provider"

/** RU / KZ / EN: тот же раздел и те же параметры поиска на другом языке; выбор запоминается в cookie. */
export function LocaleSwitcher({ className }: { className?: string }) {
  const { locale, t } = useI18n()
  const router = useRouter()

  function switchTo(next: string) {
    if (!isLocale(next) || next === locale) return
    document.cookie = `${LOCALE_COOKIE}=${next}; path=/; max-age=31536000; samesite=lax`
    // путь читаем в момент клика, а не через usePathname: подписка не нужна, и переключатель
    // не мешает статической сборке страниц с динамическим сегментом (/experts/[id])
    const rest = window.location.pathname.replace(/^\/(ru|kz|en)(?=\/|$)/, "")
    router.push(`/${next}${rest}${window.location.search}`, { scroll: false })
  }

  return (
    <ToggleGroup
      type="single"
      value={locale}
      onValueChange={switchTo}
      aria-label={t("locale.label")}
      spacing={0}
      className={cn("rounded-md border bg-card p-0.5 shadow-xs", className)}
    >
      {locales.map((l) => (
        <ToggleGroupItem
          key={l}
          value={l}
          lang={htmlLang[l]}
          title={localeLabels[l].native}
          className="h-7 min-w-9 rounded-[8px]! px-2 text-xs font-semibold text-muted-foreground data-[state=on]:bg-primary data-[state=on]:text-primary-foreground data-[state=on]:shadow-xs"
        >
          {localeLabels[l].short}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  )
}
