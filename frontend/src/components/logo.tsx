"use client"

import Link from "next/link"

import { useI18n } from "@/i18n/provider"
import { href } from "@/lib/nav"

export function LogoMark({ className = "size-9 text-sm" }: { className?: string }) {
  return (
    <span
      aria-hidden
      className={`grid shrink-0 place-items-center rounded-[10px] bg-linear-to-br from-[#4f46e5] to-[#7c3aed] font-heading font-extrabold tracking-tight text-white shadow-soft ${className}`}
    >
      AE
    </span>
  )
}

export function Logo() {
  const { locale, t } = useI18n()
  return (
    // доступное имя складывается из видимого текста («Expert Match AIID») и скрытого «— на главную»:
    // произносимое совпадает с видимым (правило label-in-name), голосовой ввод находит ссылку по подписи
    <Link
      href={href(locale)}
      className="flex shrink-0 items-center gap-2.5 rounded-md focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
    >
      <LogoMark />
      <span className="leading-none">
        <span className="block font-heading text-[15px] font-bold tracking-tight">Expert Match</span>
        <span className="mt-1 block text-[11px] font-medium tracking-wide text-muted-foreground">AIID</span>
      </span>
      <span className="sr-only">{t("a11y.homeSuffix")}</span>
    </Link>
  )
}
