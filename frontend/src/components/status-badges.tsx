"use client"

import { FlaskConical, WifiOff } from "lucide-react"
import { cn } from "cn"

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { useI18n } from "@/i18n/provider"
import { useBaseState } from "@/lib/active-base"

/**
 * Бейджи «Офлайн-поиск» и «Данные синтетические» с пояснением во всплывающей подсказке.
 * Со своей базой данные уже не синтетические — этот бейдж убирается, о базе говорит плашка под шапкой.
 */
export function StatusBadges({ className }: { className?: string }) {
  const { t } = useI18n()
  const { custom } = useBaseState()
  const items = [
    {
      icon: WifiOff,
      label: t("badges.offline"),
      hint: t("badges.offlineHint"),
      tone: "border-success/25 bg-success-soft text-success",
    },
    {
      icon: FlaskConical,
      label: t("badges.synthetic"),
      hint: t("badges.syntheticHint"),
      tone: "border-warning/25 bg-warning-soft text-warning",
    },
  ].filter((item) => !custom || item.icon !== FlaskConical)
  return (
    <ul className={cn("flex flex-wrap items-center gap-2", className)}>
      {items.map(({ icon: Icon, label, hint, tone }) => (
        <li key={label}>
          <Tooltip>
            <TooltipTrigger asChild>
              {/* фокус с клавиатуры показывает подсказку; aria-describedby ставит Radix */}
              <span
                tabIndex={0}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium whitespace-nowrap",
                  "focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
                  tone,
                )}
              >
                <Icon aria-hidden className="size-3.5" />
                {label}
              </span>
            </TooltipTrigger>
            <TooltipContent sideOffset={6}>{hint}</TooltipContent>
          </Tooltip>
        </li>
      ))}
    </ul>
  )
}
