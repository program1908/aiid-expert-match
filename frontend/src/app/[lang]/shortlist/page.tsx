import { ShortlistView } from "@/components/shortlist/shortlist-view"
import { getI18n } from "@/i18n/dictionaries"
import { sectionMetadata } from "@/lib/page-metadata"

export const generateMetadata = () => sectionMetadata("shortlist")

/** Шорт-лист (localStorage): список, сравнение 2–3 экспертов, «Скопировать для заказчика», CSV. */
export default async function ShortlistPage() {
  const { t } = await getI18n()
  return (
    <div className="mx-auto w-full max-w-[1400px] px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
      <h1 className="mb-5 text-3xl font-extrabold sm:text-4xl">{t("shortlist.title")}</h1>
      <ShortlistView />
    </div>
  )
}
