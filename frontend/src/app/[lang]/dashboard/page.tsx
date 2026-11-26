import { DashboardView } from "@/components/dashboard/dashboard"
import { getI18n } from "@/i18n/dictionaries"
import { sectionMetadata } from "@/lib/page-metadata"

export const generateMetadata = () => sectionMetadata("dashboard")

/** Дашборд выбранной базы: плитки, топ-5 компетенций (вся база и отрасль), занятость по отраслям, загрузка своего CSV. */
export default async function DashboardPage() {
  const { t } = await getI18n()
  return (
    <div className="mx-auto w-full max-w-[1400px] px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
      <h1 className="text-3xl font-extrabold sm:text-4xl">{t("nav.dashboard")}</h1>
      <p className="mt-2 max-w-2xl text-muted-foreground">{t("dashboard.subtitle")}</p>
      <div className="mt-6">
        <DashboardView />
      </div>
    </div>
  )
}
