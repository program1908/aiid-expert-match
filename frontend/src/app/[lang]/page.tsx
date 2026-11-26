import { Sparkles } from "lucide-react"
import { Suspense } from "react"

import { Features } from "@/components/home/features"
import { HeroBackdrop } from "@/components/home/hero-backdrop"
import { SearchPanel, SearchPanelFromUrl } from "@/components/home/search-panel"
import { SearchResultsFromUrl } from "@/components/search/search-results-from-url"
import { getI18n } from "@/i18n/dictionaries"

/**
 * Главная: hero с поиском и выдача под ним. Состояние поиска — в адресе (?q=…), страница остаётся статической:
 * панель и выдача читают адрес на клиенте внутри <Suspense>. Когда есть выдача (data-results), вариант results:
 * сжимает hero и прячет блок «Что умеет поиск» — без JS, через :has().
 */
export default async function HomePage() {
  const { t } = await getI18n()
  return (
    <div data-home="" className="flex flex-1 flex-col">
      <section className="relative isolate">
        <HeroBackdrop />
        <div className="mx-auto w-full max-w-[1400px] px-4 pt-12 pb-14 sm:px-6 sm:pt-20 sm:pb-16 lg:px-8 lg:pt-24 results:pt-6 results:pb-20 sm:results:pt-10 lg:results:pt-10">
          {/* Текст hero без анимации появления: подзаголовок — элемент LCP на телефоне, а проявление из прозрачности
              Chrome засчитывает только в конце (≈ +0,8 с к LCP). Появляется только панель поиска ниже. */}
          <div className="mx-auto max-w-3xl text-center results:sr-only">
            <p className="inline-flex items-center gap-2 rounded-full border border-primary/20 bg-card/80 px-3 py-1 text-xs font-semibold text-brand shadow-xs backdrop-blur">
              <Sparkles aria-hidden className="size-3.5" />
              {t("home.eyebrow")}
            </p>
            <h1 className="mt-5 text-[2.15rem] leading-[1.1] font-extrabold text-balance sm:text-5xl lg:text-6xl">
              {t("home.titleStart")} <span className="text-gradient-brand">{t("home.titleAccent")}</span>
            </h1>
            <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-pretty text-muted-foreground sm:text-lg">
              {t("home.subtitle")}
            </p>
          </div>

          <div className="mx-auto mt-9 max-w-4xl transition-none animate-in delay-100 duration-700 fill-mode-both fade-in slide-in-from-bottom-4 sm:mt-12 results:mt-0 sm:results:mt-0">
            {/* статическая оболочка рисует ту же панель без параметров; с ?q=… значения подставятся из адреса */}
            <Suspense fallback={<SearchPanel />}>
              <SearchPanelFromUrl />
            </Suspense>
          </div>

          <div className="mx-auto max-w-4xl">
            <Suspense fallback={null}>
              <SearchResultsFromUrl />
            </Suspense>
          </div>
        </div>
      </section>
      <div className="results:hidden">
        <Features />
      </div>
    </div>
  )
}
