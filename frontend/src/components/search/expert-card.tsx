"use client"

import { cn } from "cn"
import { Check, ThumbsDown, ThumbsUp } from "lucide-react"
import Link from "next/link"
import type { ReactNode } from "react"

import { ExpertAvatar } from "@/components/expert-avatar"
import { ExpertMeta } from "@/components/expert-meta"
import { Button } from "@/components/ui/button"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { useI18n } from "@/i18n/provider"
import type { QueryLang, SearchHit } from "@/lib/api"
import { isPlainClick, openExpertSheet } from "@/lib/expert-sheet"
import { ShortlistToggle } from "@/components/shortlist/shortlist-toggle"
import { expertHref } from "@/lib/nav"

import { finalPercent, MatchMeter, ReasonList, SkillTags } from "./match-details"

export type Verdict = "up" | "down"

type Props = {
  hit: SearchHit
  query: string
  /** учитывать ли занятость — передаётся на страницу профиля */
  useAvailability: boolean
  /** язык запроса: на нём написаны обоснования */
  lang: QueryLang
  /** порядковый номер в выдаче — задержка анимации полосы */
  index: number
  liked: boolean
  onVote: (hit: SearchHit, verdict: Verdict) => void
}

export function ExpertCard({ hit, query, useAvailability, lang, index, liked, onVote }: Props) {
  const { t, locale } = useI18n()
  const { expert } = hit
  const titleId = `expert-${expert.id}-name`
  const final = finalPercent(hit)

  return (
    <article aria-labelledby={titleId} className="rounded-lg border border-border/80 bg-card shadow-soft">
      <div className="grid grid-cols-1 gap-4 p-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:gap-8 sm:p-6 sm:pb-5">
        <header className="flex min-w-0 gap-4">
          <ExpertAvatar initials={expert.initials} color={expert.avatar_color} />
          <div className="min-w-0">
            <h3 id={titleId} className="text-lg leading-snug font-bold">
              {expert.name}
            </h3>
            <p className="text-sm text-muted-foreground">{expert.title}</p>
            <ExpertMeta expert={expert} className="mt-2.5" />
          </div>
        </header>
        <MatchMeter
          final={final}
          raw={hit.match_percent}
          factor={hit.availability_factor}
          index={index}
          className="border-t border-border/60 pt-3 sm:border-0 sm:pt-0"
        />
      </div>

      <div className="px-4 pb-4 sm:px-6 sm:pb-5">
        <h4 className="font-sans text-[13px] font-semibold tracking-normal">{t("results.why")}</h4>
        <ReasonList
          reasons={hit.reasons}
          matchedSkills={hit.matched_skills}
          matchedRequirements={hit.matched_requirements}
          lang={lang}
          className="mt-2"
        />
        <SkillTags skills={expert.skills} matched={hit.matched_skills} className="mt-3.5" />
      </div>

      {/* телефон: две кнопки на всю ширину, ниже строка «Подходит? 👍 👎»; с sm — всё в одну строку */}
      <footer className="flex flex-wrap items-center gap-2 border-t border-border/70 px-4 py-3 sm:px-6">
        <Button asChild variant="outline" className="h-9 flex-1 px-3 sm:flex-none sm:px-3.5">
          {/* настоящая ссылка на страницу профиля; обычный клик открывает выезжающую панель */}
          <Link
            href={expertHref(locale, expert.id, { query, useAvailability })}
            onClick={(e) => {
              if (!isPlainClick(e)) return
              e.preventDefault()
              openExpertSheet(expert.id)
            }}
          >
            {t("results.details")}
            <span className="sr-only">: {expert.name}</span>
          </Link>
        </Button>
        <ShortlistToggle
          snapshot={{
            id: expert.id,
            name: expert.name,
            initials: expert.initials,
            avatar_color: expert.avatar_color,
            title: expert.title,
            industry: expert.industry,
            query,
            match_percent: final,
            reasons: hit.reasons,
          }}
          className="flex-1 sm:flex-none"
        />

        <div className="flex w-full items-center gap-1 sm:ml-auto sm:w-auto">
          <span aria-hidden className="mr-auto text-[13px] text-muted-foreground sm:mr-1">
            {t("results.fits")}
          </span>
          <IconAction
            label={liked ? t("results.upDone") : t("results.up")}
            pressed={liked}
            onClick={() => {
              if (!liked) onVote(hit, "up") // повторная отметка не нужна: отзыв уже в журнале
            }}
            className={cn(liked ? "bg-success-soft text-success hover:bg-success-soft hover:text-success" : "hover:text-success")}
          >
            {liked ? <Check aria-hidden /> : <ThumbsUp aria-hidden />}
          </IconAction>
          <IconAction label={t("results.down")} onClick={() => onVote(hit, "down")} className="hover:bg-danger-soft hover:text-danger">
            <ThumbsDown aria-hidden />
          </IconAction>
        </div>
      </footer>
    </article>
  )
}

function IconAction({
  label,
  pressed,
  onClick,
  className,
  children,
}: {
  label: string
  pressed?: boolean
  onClick: () => void
  className?: string
  children: ReactNode
}) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label={label}
          aria-pressed={pressed}
          onClick={onClick}
          className={cn("size-9 text-muted-foreground [&_svg:not([class*='size-'])]:size-4.5", className)}
        >
          {children}
        </Button>
      </TooltipTrigger>
      <TooltipContent sideOffset={6}>{label}</TooltipContent>
    </Tooltip>
  )
}
