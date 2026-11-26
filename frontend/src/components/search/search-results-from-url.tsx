"use client"

import dynamic from "next/dynamic"
import { useSearchParams } from "next/navigation"
import { useEffect, useRef } from "react"

import { parseSearchState, toSearchParams } from "@/lib/search-state"

import { ResultsSkeleton } from "./results-skeleton"

// код выдачи (карточки, обоснования, панель профиля, анимации) — отдельным чанком: на главной без запроса
// он не нужен. Пока чанк грузится, стоит та же секция data-results со скелетоном — hero сжимается сразу.
const SearchResults = dynamic(() => import("./search-results").then((m) => m.SearchResults), {
  loading: () => (
    <section data-results="" aria-busy="true" className="mt-10 scroll-mt-24 sm:mt-12">
      <ResultsSkeleton count={3} />
    </section>
  ),
})

/** Выдача читает состояние из адреса — нужен <Suspense> выше (статическая страница). */
export function SearchResultsFromUrl() {
  const state = parseSearchState(useSearchParams())
  const key = toSearchParams(state).toString()
  const sectionRef = useRef<HTMLElement>(null)
  const shownKey = useRef(key) // выдача, открытая по ссылке, не прокручивается

  // чанк выдачи — заранее, но после загрузки страницы (через 2,5 с, в простое): первый поиск не ждёт его,
  // а первый экран не делит с ним канал
  useEffect(() => {
    const load = () => void import("./search-results")
    const idle = (window as Partial<Pick<Window, "requestIdleCallback">>).requestIdleCallback
    const id = setTimeout(() => (idle ? idle(load, { timeout: 3000 }) : load()), 2500)
    return () => clearTimeout(id)
  }, [])

  // запрос сменился действием пользователя (не открытие ссылки) — прокрутить к выдаче; секция может появиться
  // не сразу (чанк ещё грузится), поэтому ждём её несколько кадров
  useEffect(() => {
    if (!state.query || shownKey.current === key) return
    shownKey.current = key
    let frame = 0
    let tries = 0
    const scroll = () => {
      const el = sectionRef.current
      if (!el) {
        if (tries++ < 120) frame = requestAnimationFrame(scroll)
        return
      }
      if (el.getBoundingClientRect().top > window.innerHeight * 0.55) {
        const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches
        el.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" })
      }
    }
    scroll()
    return () => cancelAnimationFrame(frame)
  }, [key, state.query])

  if (!state.query) return null
  return <SearchResults key={key} state={state} sectionRef={sectionRef} />
}
