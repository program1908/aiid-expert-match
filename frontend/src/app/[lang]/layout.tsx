import type { Metadata, Viewport } from "next"
import { Inter, Manrope } from "next/font/google"
import { preconnect } from "react-dom"

import "../globals.css"

import { AssistantLauncher } from "@/components/assistant/assistant-launcher"
import { BaseBar } from "@/components/base-bar"
import { Providers } from "@/components/providers"
import { SiteFooter } from "@/components/site-footer"
import { SiteHeader, StatusStrip } from "@/components/site-header"
import { htmlLang, locales } from "@/i18n/config"
import { getI18n } from "@/i18n/dictionaries"
import { API_URL } from "@/lib/api"

// cyrillic-ext — казахские буквы (ә, ғ, қ, ң, ө, ұ, ү, һ, і). Предзагружается и на ru/en: на главной есть
// кнопка-пример «Қазақша», без предзагрузки файл находится поздно и FCP на телефоне хуже (проверено Lighthouse)
const inter = Inter({ subsets: ["latin", "cyrillic", "cyrillic-ext"], variable: "--font-inter", display: "swap" })
const manrope = Manrope({ subsets: ["latin", "cyrillic", "cyrillic-ext"], variable: "--font-manrope", display: "swap" })

/** Каждая страница собирается статически для ru, kz и en. */
export async function generateStaticParams() {
  return locales.map((lang) => ({ lang }))
}

/** Адрес сайта для абсолютных ссылок в метаданных. Читается при сборке: страницы статические. */
function siteUrl(): string {
  if (process.env.NEXT_PUBLIC_SITE_URL) return process.env.NEXT_PUBLIC_SITE_URL
  if (process.env.VERCEL_PROJECT_PRODUCTION_URL) return `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}`
  return "http://localhost:3000"
}

export async function generateMetadata(): Promise<Metadata> {
  const { t } = await getI18n()
  return {
    // абсолютные адреса для hreflang и превью ссылки (og:image): NEXT_PUBLIC_SITE_URL → основной домен проекта
    // на Vercel (системная переменная VERCEL_PROJECT_PRODUCTION_URL, без протокола) → локально :3000
    metadataBase: new URL(siteUrl()),
    title: { default: t("meta.title"), template: "%s · AIID Expert Match" },
    description: t("meta.description"),
    applicationName: "AIID Expert Match",
    alternates: { languages: { ru: "/ru", kk: "/kz", en: "/en" } },
  }
}

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f7f8fc" },
    { media: "(prefers-color-scheme: dark)", color: "#0a0c14" },
  ],
}

export default async function RootLayout({ children }: LayoutProps<"/[lang]">) {
  const { locale, messages, t } = await getI18n()
  // данные приходят из браузера в FastAPI (другой порт/домен) — соединение открывается заранее
  preconnect(API_URL, { crossOrigin: "anonymous" })
  return (
    // suppressHydrationWarning: next-themes ставит класс dark до гидрации
    <html lang={htmlLang[locale]} className={`${inter.variable} ${manrope.variable}`} suppressHydrationWarning>
      <body className="flex min-h-dvh flex-col">
        <a
          href="#main"
          className="sr-only rounded-md bg-primary px-3 py-2 text-sm font-medium text-primary-foreground focus:not-sr-only focus:fixed focus:top-3 focus:left-4 focus:z-50"
        >
          {t("a11y.skip")}
        </a>
        <Providers locale={locale} messages={messages}>
          <SiteHeader />
          <StatusStrip />
          <BaseBar />
          <main id="main" tabIndex={-1} className="flex flex-1 flex-col outline-none">
            {children}
          </main>
          <SiteFooter />
          <AssistantLauncher />
        </Providers>
      </body>
    </html>
  )
}
