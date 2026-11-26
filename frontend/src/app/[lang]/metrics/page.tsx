import { Database } from "lucide-react"

import { MetricsView } from "@/components/metrics/metrics-view"
import { getI18n } from "@/i18n/dictionaries"
import { sectionMetadata } from "@/lib/page-metadata"

export const generateMetadata = () => sectionMetadata("metrics")

/**
 * Метрики качества поиска: «до → после», история версий (metrics_before → metrics_v1 → текущие), варианты.
 * Всегда по демо-базе: эталоны размечены под неё, загруженный CSV на эти цифры не влияет.
 */
export default async function MetricsPage() {
  const { t } = await getI18n()
  return (
    <div className="mx-auto w-full max-w-[1400px] px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
      <h1 className="text-3xl font-extrabold sm:text-4xl">{t("nav.metrics")}</h1>
      <p className="mt-2 max-w-3xl text-muted-foreground">{t("metrics.subtitle")}</p>
      <p className="mt-2 mb-12 flex max-w-3xl items-start gap-2 text-sm font-medium text-foreground">
        <Database aria-hidden className="mt-0.5 size-4 shrink-0 text-brand" />
        {t("metrics.demoOnly")}
      </p>
      <MetricsView />
    </div>
  )
}
