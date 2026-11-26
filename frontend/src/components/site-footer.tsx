import { FooterNote } from "@/components/footer-note"
import { LogoMark } from "@/components/logo"
import { getI18n } from "@/i18n/dictionaries"

export async function SiteFooter() {
  const { t } = await getI18n()
  return (
    // нижний отступ — место под плавающую кнопку «AI-ассистент» (48 px + 16/24 px от края экрана):
    // в конце прокрутки она не закрывает ни подвал, ни последний блок страницы
    <footer className="mt-auto border-t border-border/70">
      <div className="mx-auto flex w-full max-w-[1400px] flex-col gap-3 px-4 pt-8 pb-24 text-sm sm:pb-28 text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
        <FooterNote />
        <p className="flex items-center gap-2">
          <LogoMark className="size-6 rounded-[7px] text-[10px]" />
          {t("footer.made")}
        </p>
      </div>
    </footer>
  )
}
