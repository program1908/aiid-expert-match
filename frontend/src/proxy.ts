import { NextResponse, type NextRequest } from "next/server"

import { defaultLocale, isLocale, LOCALE_COOKIE, type Locale } from "@/i18n/config"

/** Язык из Accept-Language: kk/kz → kz, en → en, ru → ru (по убыванию q). */
function fromAcceptLanguage(header: string | null): Locale | null {
  if (!header) return null
  const ranked = header
    .split(",")
    .map((part) => {
      const [tag, q] = part.trim().split(";q=")
      return { lang: tag.toLowerCase().split("-")[0], q: q ? Number(q) : 1 }
    })
    .sort((a, b) => b.q - a.q)
  for (const { lang } of ranked) {
    if (lang === "kk" || lang === "kz") return "kz"
    if (lang === "ru" || lang === "en") return lang
  }
  return null
}

/** Адрес без локали (/, /experts) → /<язык>/…: cookie выбора, затем Accept-Language, иначе ru. */
export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl
  const first = pathname.split("/")[1]
  if (isLocale(first)) return NextResponse.next()

  const saved = request.cookies.get(LOCALE_COOKIE)?.value
  const locale = isLocale(saved) ? saved : (fromAcceptLanguage(request.headers.get("accept-language")) ?? defaultLocale)
  const url = request.nextUrl.clone()
  url.pathname = `/${locale}${pathname === "/" ? "" : pathname}`
  return NextResponse.redirect(url)
}

export const config = {
  // всё, кроме служебных путей Next.js и файлов с расширением (иконки, картинки)
  matcher: ["/((?!_next|api|.*\\..*).*)"],
}
