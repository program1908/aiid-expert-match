import { cn } from "cn"
import type { LucideIcon } from "lucide-react"
import type { ReactNode } from "react"

const TONES = {
  neutral: { box: "border-border/80 bg-card", icon: "bg-brand-soft text-brand" },
  warning: { box: "border-warning/30 bg-warning-soft", icon: "bg-card text-warning" },
  danger: { box: "border-danger/30 bg-danger-soft", icon: "bg-card text-danger" },
} as const

/**
 * Сообщение вместо (или над) выдачей: пусто, сильных совпадений нет, сервер недоступен.
 * Всегда говорит, что случилось и что сделать дальше; действия — в actions.
 */
export function StateNote({
  icon: Icon,
  title,
  tone = "neutral",
  compact = false,
  role,
  children,
  actions,
}: {
  icon: LucideIcon
  title: string
  tone?: keyof typeof TONES
  /** узкая плашка над карточками, а не отдельный блок */
  compact?: boolean
  role?: "alert" | "status" | "note"
  children?: ReactNode
  actions?: ReactNode
}) {
  const t = TONES[tone]
  return (
    <div
      role={role}
      className={cn(
        "flex gap-3.5 rounded-lg border text-sm",
        compact ? "px-4 py-3 sm:items-center" : "flex-col items-center px-6 py-10 text-center shadow-soft sm:px-10",
        t.box,
      )}
    >
      <span className={cn("grid shrink-0 place-items-center rounded-md", compact ? "size-8" : "size-12", t.icon)}>
        <Icon aria-hidden className={compact ? "size-4" : "size-6"} />
      </span>
      <div className={cn("min-w-0", compact ? "flex flex-1 flex-col gap-2 sm:flex-row sm:items-center sm:gap-4" : "max-w-lg")}>
        <div className="min-w-0 flex-1">
          <p className={cn("font-semibold text-foreground", !compact && "font-heading text-lg")}>{title}</p>
          {children ? <div className={cn("leading-relaxed text-foreground/80", !compact && "mt-1.5 text-muted-foreground")}>{children}</div> : null}
        </div>
        {actions ? <div className={cn("flex flex-wrap gap-2", !compact && "mt-5 justify-center")}>{actions}</div> : null}
      </div>
    </div>
  )
}
