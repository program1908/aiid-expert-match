"use client"

import { cn } from "cn"
import { Check, Copy, FlaskConical, Languages, Mail, Phone, Send, Star } from "lucide-react"
import Link from "next/link"
import { useState, type ReactNode } from "react"

import { ExpertAvatar } from "@/components/expert-avatar"
import { ExpertMeta, MetaItem } from "@/components/expert-meta"
import { MotionScope } from "@/components/motion-scope"
import { finalPercent, MatchMeter, ReasonList, SkillTags } from "@/components/search/match-details"
import { ShortlistToggle } from "@/components/shortlist/shortlist-toggle"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/provider"
import type { ExpertDetail, ExpertFull, QueryMatch, SimilarExpert } from "@/lib/api"
import { formatNumber } from "@/lib/format"
import { expertHref } from "@/lib/nav"

export type ProfileVariant = "page" | "sheet"

type Props = {
  detail: ExpertDetail
  variant: ProfileVariant
  /** запрос, с которого пришли (для ссылок на похожих) */
  query: string | null
  useAvailability: boolean
  /** заголовок с именем: на странице — h1, в панели — SheetTitle (нужен Radix для доступности) */
  renderName: (name: string) => ReactNode
  /** клик по похожему эксперту в панели — сменить профиль в ней же; на странице — обычная ссылка */
  onSelectSimilar?: (id: string) => void
}

/**
 * Профиль эксперта: шапка, «почему подходит под ваш запрос» (если пришли с поиска), об эксперте, навыки,
 * проекты по годам, «Связаться» и похожие эксперты. Данные синтетические, контакты вымышленные.
 */
export function ExpertProfile({ detail, variant, query, useAvailability, renderName, onSelectSimilar }: Props) {
  const { t } = useI18n()
  const { expert, match, similar } = detail
  const H = variant === "page" ? "h2" : "h3"

  const header = (
    <ProfileHeader expert={expert} match={match} useAvailability={useAvailability} renderName={renderName} variant={variant} />
  )
  const why = match ? <WhyFits match={match} H={H} useAvailability={useAvailability} /> : null
  const contact = <ContactCard expert={expert} H={H} />
  const body = (
    <>
      <Section title={t("expert.about")} H={H}>
        <p className="max-w-prose text-[15px] leading-relaxed text-foreground/90">{expert.bio}</p>
      </Section>
      <Section title={t("expert.skills")} H={H}>
        <SkillTags skills={expert.skills} matched={match?.matched_skills} />
      </Section>
      {expert.projects.length ? (
        <Section title={t("expert.projects")} H={H}>
          <ProjectList projects={expert.projects} />
        </Section>
      ) : null}
    </>
  )
  const similarBlock = similar.length ? (
    <SimilarExperts items={similar} H={H} query={query} useAvailability={useAvailability} onSelect={onSelectSimilar} />
  ) : null

  if (variant === "sheet") {
    return (
      <div className="flex flex-col gap-7">
        {header}
        {why}
        {contact}
        {body}
        {similarBlock}
      </div>
    )
  }
  // «Связаться» на телефоне — сразу после обоснования (а не после проектов), на десктопе — в липкой правой колонке;
  // скрытый экземпляр (display: none) не попадает ни на экран, ни к экранным дикторам
  return (
    <div className="grid grid-cols-1 gap-8 lg:grid-cols-[minmax(0,1fr)_340px] lg:gap-10">
      <div className="flex min-w-0 flex-col gap-8">
        {header}
        {why}
        <div className="lg:hidden">{contact}</div>
        {body}
      </div>
      <aside className="flex flex-col gap-6 lg:sticky lg:top-24 lg:self-start">
        <div className="hidden lg:block">{contact}</div>
        {similarBlock}
      </aside>
    </div>
  )
}

function ProfileHeader({
  expert,
  match,
  useAvailability,
  renderName,
  variant,
}: {
  expert: ExpertFull
  match: QueryMatch | null
  useAvailability: boolean
  renderName: Props["renderName"]
  variant: ProfileVariant
}) {
  const { t, locale, language } = useI18n()
  return (
    <header className="flex gap-4 sm:gap-5">
      <ExpertAvatar initials={expert.initials} color={expert.avatar_color} size="lg" className={variant === "sheet" ? "size-16 text-xl" : undefined} />
      <div className="min-w-0 pt-0.5">
        {renderName(expert.name)}
        <p className="mt-1 text-[15px] text-muted-foreground">{expert.title}</p>
        <ExpertMeta expert={expert} className="mt-3">
          {expert.rating != null ? (
            <MetaItem icon={<Star aria-hidden className="size-3.5 fill-current text-warning" />}>
              <span aria-hidden>{formatNumber(locale, expert.rating, 1)}</span>
              <span className="sr-only">{t("expert.rating", { rating: formatNumber(locale, expert.rating, 1) })}</span>
            </MetaItem>
          ) : null}
          {expert.languages.length ? (
            <MetaItem icon={<Languages aria-hidden className="size-3.5" />}>
              <span className="sr-only">{t("expert.languages")}: </span>
              {expert.languages.map(language).join(", ")}
            </MetaItem>
          ) : null}
        </ExpertMeta>
        {/* в шорт-лист — со снимком обоснования, если пришли с поиска */}
        <ShortlistToggle
          className="mt-4"
          snapshot={{
            id: expert.id,
            name: expert.name,
            initials: expert.initials,
            avatar_color: expert.avatar_color,
            title: expert.title,
            industry: expert.industry,
            ...(match ? { query: match.query, match_percent: finalPercent(match, useAvailability), reasons: match.reasons } : {}),
          }}
        />
      </div>
    </header>
  )
}

function Section({ title, H, children }: { title: string; H: "h2" | "h3"; children: ReactNode }) {
  return (
    <section>
      <H className="mb-3 text-base font-bold">{title}</H>
      {children}
    </section>
  )
}

/** «Почему подходит под ваш запрос» — тот же разбор и тот же итоговый процент, что в выдаче. */
function WhyFits({ match, H, useAvailability }: { match: QueryMatch; H: "h2" | "h3"; useAvailability: boolean }) {
  const { t } = useI18n()
  const final = finalPercent(match, useAvailability)
  return (
    <section className="rounded-lg border border-primary/20 bg-brand-soft/50 p-4 sm:p-5">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between sm:gap-6">
        <div className="min-w-0">
          <H className="text-base font-bold">{t("expert.whyTitle")}</H>
          <p className="mt-1 text-[13px] text-muted-foreground">{t("expert.whyQuery", { query: match.query })}</p>
        </div>
        {/* полоса совпадения анимируется (framer) — функции анимации грузятся только здесь и в выдаче */}
        <MotionScope>
          <MatchMeter
            final={final}
            raw={match.match_percent}
            factor={useAvailability ? match.availability_factor : 1}
            className="sm:w-40"
          />
        </MotionScope>
      </div>
      <ReasonList
        reasons={match.reasons}
        matchedSkills={match.matched_skills}
        matchedRequirements={match.matched_requirements}
        lang={match.lang}
        className="mt-3"
      />
    </section>
  )
}

/** Проекты от новых к старым; год — отдельной колонкой (это хронология). */
function ProjectList({ projects }: { projects: ExpertFull["projects"] }) {
  const { t } = useI18n()
  const sorted = projects.toSorted((a, b) => (b.year ?? 0) - (a.year ?? 0))
  return (
    <ol className="divide-y divide-border/70 rounded-lg border border-border/80 bg-card">
      {sorted.map((p) => (
        <li key={`${p.year}-${p.title}`} className="grid grid-cols-[3.5rem_minmax(0,1fr)] gap-3 px-4 py-3 text-[14.5px] leading-snug">
          <span className={cn("font-heading font-bold tabular-nums", p.year ? "text-brand" : "text-xs font-medium text-muted-foreground")}>
            {p.year ?? t("expert.noYear")}
          </span>
          <span>{p.title}</span>
        </li>
      ))}
    </ol>
  )
}

/** «Связаться»: почта, Telegram, телефон и «Скопировать контакты». Плашка: контакты вымышленные. */
function ContactCard({ expert, H }: { expert: ExpertFull; H: "h2" | "h3" }) {
  const { t } = useI18n()
  const c = expert.contacts
  const [copy, setCopy] = useState<"idle" | "done" | "failed">("idle")
  const rows = [
    { key: "email", icon: Mail, label: t("expert.email"), value: c.email, url: c.email_url, external: false },
    { key: "telegram", icon: Send, label: t("expert.telegram"), value: c.telegram, url: c.telegram_url, external: true },
    { key: "phone", icon: Phone, label: t("expert.phone"), value: c.phone, url: c.phone_url, external: false },
  ].filter((r) => r.value)

  async function onCopy() {
    const text = [
      `${expert.name} — ${expert.title}`,
      ...rows.map((r) => `${r.label}: ${r.value}`),
      ...(c.fictional ? [`(${t("expert.fictional")})`] : []),
    ].join("\n")
    try {
      await navigator.clipboard.writeText(text)
      setCopy("done")
    } catch {
      setCopy("failed")
    }
    window.setTimeout(() => setCopy("idle"), 2500)
  }

  return (
    <section className="rounded-lg border border-border/80 bg-card p-4 shadow-soft sm:p-5">
      <H className="text-base font-bold">{t("expert.contact")}</H>
      {rows.length ? (
        <>
          <ul className="mt-3 flex flex-col gap-2">
            {rows.map(({ key, icon: Icon, label, value, url, external }) => (
              <li key={key}>
                <Button asChild variant="outline" className="h-auto w-full justify-start gap-3 px-3 py-2.5 text-left whitespace-normal">
                  <a href={url ?? undefined} {...(external ? { target: "_blank", rel: "noopener noreferrer" } : {})}>
                    <span className="grid size-8 shrink-0 place-items-center rounded-md bg-brand-soft text-brand">
                      <Icon aria-hidden className="size-4" />
                    </span>
                    <span className="flex min-w-0 flex-col">
                      <span className="text-xs font-medium text-muted-foreground">{label}</span>
                      <ContactValue kind={key} value={value ?? ""} />
                    </span>
                  </a>
                </Button>
              </li>
            ))}
          </ul>
          <Button type="button" className="mt-3 h-10 w-full" onClick={onCopy}>
            {copy === "done" ? <Check aria-hidden data-icon="inline-start" /> : <Copy aria-hidden data-icon="inline-start" />}
            {copy === "done" ? t("expert.copied") : t("expert.copy")}
          </Button>
          <p aria-live="polite" className={cn("text-xs", copy === "failed" ? "mt-2 text-danger" : "sr-only")}>
            {copy === "done" ? t("expert.copied") : copy === "failed" ? t("expert.copyFailed") : ""}
          </p>
        </>
      ) : (
        <p className="mt-2 text-sm text-muted-foreground">{t("expert.noContacts")}</p>
      )}
      {c.fictional ? (
        <p role="note" className="mt-4 flex gap-2.5 rounded-md border border-warning/30 bg-warning-soft px-3 py-2.5 text-[13px] leading-snug">
          <FlaskConical aria-hidden className="mt-0.5 size-4 shrink-0 text-warning" />
          <span>
            <span className="font-semibold text-foreground">{t("expert.fictional")}</span>
            <span className="mt-0.5 block text-foreground/75">{t("expert.fictionalHint")}</span>
          </span>
        </p>
      ) : null}
    </section>
  )
}

const NBSP = " "

/**
 * Контакт без разрывов посреди слова. Почта — две неразрывные части («имя» и «@домен»): перенос возможен
 * только перед «@», а если часть всё равно не помещается — многоточие. Полное значение — в подсказке (title).
 */
function ContactValue({ kind, value }: { kind: string; value: string }) {
  const at = kind === "email" ? value.lastIndexOf("@") : -1
  if (at > 0) {
    return (
      <span title={value} className="text-sm font-semibold">
        <span className="inline-block max-w-full truncate align-bottom">{value.slice(0, at)}</span>
        <wbr />
        <span className="inline-block max-w-full truncate align-bottom">{value.slice(at)}</span>
      </span>
    )
  }
  return (
    <span title={value} className="block truncate text-sm font-semibold">
      {kind === "phone" ? value.replaceAll(" ", NBSP) : value}
    </span>
  )
}

function SimilarExperts({
  items,
  H,
  query,
  useAvailability,
  onSelect,
}: {
  items: SimilarExpert[]
  H: "h2" | "h3"
  query: string | null
  useAvailability: boolean
  onSelect?: (id: string) => void
}) {
  const { t, locale } = useI18n()
  return (
    <section>
      <H className="mb-3 text-base font-bold">{t("expert.similar")}</H>
      <ul className="flex flex-col gap-2">
        {items.map(({ expert: e, similarity, shared_skills }) => (
          <li key={e.id}>
            <Link
              href={expertHref(locale, e.id, { query, useAvailability })}
              onClick={(ev) => {
                if (!onSelect || ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return
                ev.preventDefault()
                onSelect(e.id)
              }}
              className="flex gap-3 rounded-lg border border-border/80 bg-card p-3 transition-colors hover:border-primary/40 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
            >
              <ExpertAvatar initials={e.initials} color={e.avatar_color} className="size-10 rounded-md text-sm" />
              <span className="flex min-w-0 flex-col">
                <span className="truncate text-sm font-semibold">{e.name}</span>
                <span className="truncate text-[13px] text-muted-foreground">{e.title}</span>
                <span className="mt-1 text-xs text-muted-foreground">
                  {t("expert.similarity", { p: Math.round(similarity * 100) })}
                </span>
                {shared_skills.length ? (
                  <span className="mt-0.5 line-clamp-2 text-xs text-muted-foreground">
                    {t("expert.shared", { skills: shared_skills.slice(0, 3).join(", ") })}
                  </span>
                ) : null}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
