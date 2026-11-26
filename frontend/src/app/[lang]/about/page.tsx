import { About } from "@/components/about/about"
import { getI18n } from "@/i18n/dictionaries"
import { sectionMetadata } from "@/lib/page-metadata"

export const generateMetadata = () => sectionMetadata("about")

/** О проекте: как работает поиск (4 шага на реальном запросе), состав, данные, ограничения, лицензии. */
export default async function AboutPage() {
  const { t } = await getI18n()
  return (
    <div className="mx-auto w-full max-w-[1400px] px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
      <h1 className="text-3xl font-extrabold sm:text-4xl">{t("nav.about")}</h1>
      <p className="mt-3 mb-10 max-w-3xl text-base leading-relaxed text-foreground/85 sm:text-lg">{t("about.lead")}</p>
      <About />
    </div>
  )
}
