"use client"

import { LazyMotion, MotionConfig } from "framer-motion"
import type { ReactNode } from "react"

// функции анимации framer-motion (domMax, ≈ 45 КБ) — отдельным чанком и только там, где есть анимации
const loadFeatures = () => import("@/lib/motion-features").then((m) => m.default)

/**
 * Обёртка для мест с анимациями (выдача, профиль): LazyMotion грузит функции анимации, MotionConfig уважает
 * «уменьшить движение». На страницах без анимаций (главная без запроса, дашборд, метрики) framer не грузится.
 */
export function MotionScope({ children }: { children: ReactNode }) {
  return (
    <LazyMotion features={loadFeatures} strict>
      <MotionConfig reducedMotion="user">{children}</MotionConfig>
    </LazyMotion>
  )
}
