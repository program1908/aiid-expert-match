import type { Metadata } from "next"

import { getI18n } from "@/i18n/dictionaries"
import type { NavKey } from "@/lib/nav"

/** Заголовок вкладки браузера для раздела: «Эксперты · AIID Expert Match». */
export async function sectionMetadata(section: NavKey): Promise<Metadata> {
  const { t } = await getI18n()
  return { title: t(`nav.${section}`) }
}
