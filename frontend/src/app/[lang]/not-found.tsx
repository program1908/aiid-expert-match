import { ArrowLeft, SearchX } from "lucide-react"
import Link from "next/link"

import { Button } from "@/components/ui/button"
import { getI18n } from "@/i18n/dictionaries"
import { href } from "@/lib/nav"

export default async function NotFound() {
  const { locale, t } = await getI18n()
  return (
    <div className="mx-auto w-full max-w-[1400px] px-4 py-20 text-center sm:px-6 sm:py-28 lg:px-8">
      <span className="mx-auto grid size-12 place-items-center rounded-md bg-brand-soft text-brand">
        <SearchX aria-hidden className="size-6" />
      </span>
      <p className="mt-5 font-heading text-sm font-bold text-brand">404</p>
      <h1 className="mt-1 text-2xl font-bold sm:text-3xl">{t("notFound.title")}</h1>
      <p className="mt-3 text-muted-foreground">{t("notFound.text")}</p>
      <Button asChild className="mt-7 h-10 px-4">
        <Link href={href(locale)}>
          <ArrowLeft aria-hidden data-icon="inline-start" />
          {t("notFound.back")}
        </Link>
      </Button>
    </div>
  )
}
