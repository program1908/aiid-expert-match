import { CalendarClock, Languages, ListChecks, ShieldCheck } from "lucide-react"

import { getI18n } from "@/i18n/dictionaries"

const FEATURES = [
  { key: "languages", icon: Languages },
  { key: "reasons", icon: ListChecks },
  { key: "availability", icon: CalendarClock },
  { key: "offline", icon: ShieldCheck },
] as const

export async function Features() {
  const { t } = await getI18n()
  return (
    <section aria-labelledby="features-title" className="mx-auto w-full max-w-[1400px] px-4 pb-20 sm:px-6 lg:px-8">
      <h2 id="features-title" className="sr-only">
        {t("home.featuresTitle")}
      </h2>
      <ul className="mx-auto grid max-w-6xl gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {FEATURES.map(({ key, icon: Icon }) => (
          <li key={key} className="flex gap-4 rounded-lg border border-border/80 bg-card p-4 shadow-soft sm:block sm:p-5">
            <span className="grid size-10 shrink-0 place-items-center rounded-md bg-brand-soft text-brand">
              <Icon aria-hidden className="size-5" />
            </span>
            <div>
              <h3 className="text-base font-semibold sm:mt-4">{t(`home.features.${key}.title`)}</h3>
              <p className="mt-1 text-sm leading-relaxed text-muted-foreground sm:mt-1.5">
                {t(`home.features.${key}.text`)}
              </p>
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}
