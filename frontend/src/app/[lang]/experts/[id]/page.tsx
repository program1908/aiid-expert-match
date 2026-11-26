import { Suspense } from "react"

import { ExpertPageClient, ExpertPageFallback } from "@/components/expert/expert-page"
import { sectionMetadata } from "@/lib/page-metadata"

// вкладка браузера: «Эксперты · …», после загрузки профиль ставит «Имя · AIID Expert Match» (<title> из React 19)
export const generateMetadata = () => sectionMetadata("experts")

/** Профиль эксперта. Данные — из API в браузере; статическая оболочка — шапка и скелетон. */
export default function ExpertPage() {
  return (
    <div className="mx-auto w-full max-w-[1400px] px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
      <Suspense fallback={<ExpertPageFallback />}>
        <ExpertPageClient />
      </Suspense>
    </div>
  )
}
