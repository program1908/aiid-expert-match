"use client"

import { ThemeProvider } from "next-themes"
import type { ReactNode } from "react"

import { TooltipProvider } from "@/components/ui/tooltip"
import type { Locale } from "@/i18n/config"
import { I18nProvider } from "@/i18n/provider"
import type { Messages } from "@/i18n/translate"

export function Providers({ locale, messages, children }: { locale: Locale; messages: Messages; children: ReactNode }) {
  return (
    <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
      <I18nProvider locale={locale} messages={messages}>
        {/* анимации framer-motion — только внутри MotionScope (выдача, профиль): здесь framer не грузится */}
        <TooltipProvider delayDuration={150}>{children}</TooltipProvider>
      </I18nProvider>
    </ThemeProvider>
  )
}
