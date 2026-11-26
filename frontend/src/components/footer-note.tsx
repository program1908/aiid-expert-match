"use client"

import { FlaskConical } from "lucide-react"

import { useI18n } from "@/i18n/provider"
import { useBaseState } from "@/lib/active-base"

/** Пометка «Данные синтетические» в подвале — только для демо-базы: со своим CSV данные настоящие. */
export function FooterNote() {
  const { t } = useI18n()
  const { custom } = useBaseState()
  if (custom) return <span />
  return (
    <p className="flex items-start gap-2">
      <FlaskConical aria-hidden className="mt-0.5 size-4 shrink-0 text-warning" />
      {t("footer.note")}
    </p>
  )
}
