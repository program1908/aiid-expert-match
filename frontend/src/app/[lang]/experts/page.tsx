import { Suspense } from "react"

import { CatalogFromUrl, CatalogSkeleton } from "@/components/catalog/catalog"
import { getI18n } from "@/i18n/dictionaries"
import { sectionMetadata } from "@/lib/page-metadata"

export const generateMetadata = () => sectionMetadata("experts")

/** Каталог всех экспертов: поиск, фильтры по отрасли и занятости, сортировка, страницы (состояние — в адресе). */
export default async function ExpertsPage() {
  const { t } = await getI18n()
  return (
    <div className="mx-auto w-full max-w-[1400px] px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
      <h1 className="text-3xl font-extrabold sm:text-4xl">{t("catalog.title")}</h1>
      <div className="mt-5">
        <Suspense fallback={<CatalogSkeleton />}>
          <CatalogFromUrl />
        </Suspense>
      </div>
    </div>
  )
}
