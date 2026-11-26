"use client"

import { cn } from "cn"
import { BriefcaseBusiness, Building2, MapPin } from "lucide-react"
import type { ReactNode } from "react"

import { AvailabilityBadge } from "@/components/availability-badge"
import { useI18n } from "@/i18n/provider"
import type { ExpertBrief } from "@/lib/api"
import { plural } from "@/lib/format"

/** Отрасль, город, стаж и занятость одной строкой с иконками (без разделителей-точек). */
export function ExpertMeta({
  expert,
  showAvailability = true,
  className,
  children,
}: {
  expert: Pick<ExpertBrief, "industry" | "city" | "experience_years" | "availability_code" | "available_from">
  showAvailability?: boolean
  className?: string
  /** дополнительные пункты в конце списка (рейтинг, языки) */
  children?: ReactNode
}) {
  const { t, locale, industry } = useI18n()
  return (
    <ul className={cn("flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[13px] text-muted-foreground", className)}>
      <MetaItem icon={<Building2 aria-hidden className="size-3.5" />}>{industry(expert.industry)}</MetaItem>
      {expert.city ? <MetaItem icon={<MapPin aria-hidden className="size-3.5" />}>{expert.city}</MetaItem> : null}
      <MetaItem icon={<BriefcaseBusiness aria-hidden className="size-3.5" />}>
        {plural(t, locale, "results.years", expert.experience_years)}
      </MetaItem>
      {children}
      {showAvailability ? (
        <li>
          <AvailabilityBadge code={expert.availability_code} availableFrom={expert.available_from} />
        </li>
      ) : null}
    </ul>
  )
}

export function MetaItem({ icon, children }: { icon: ReactNode; children: ReactNode }) {
  return (
    <li className="inline-flex items-center gap-1.5">
      {icon}
      {children}
    </li>
  )
}
