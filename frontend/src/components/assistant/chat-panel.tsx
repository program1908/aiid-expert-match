"use client"

import { cn } from "cn"
import { ArrowUp, RotateCcw, TriangleAlert } from "lucide-react"
import Link from "next/link"
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react"

import { ExpertAvatar } from "@/components/expert-avatar"
import { ShortlistToggle } from "@/components/shortlist/shortlist-toggle"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/provider"
import type { AssistantExpert } from "@/lib/api"
import { retryAssistant, sendToAssistant, setAssistantOpen, useAssistant, type ChatMessage } from "@/lib/assistant-store"
import { expertHref } from "@/lib/nav"

import { ChatText } from "./chat-text"

const SUGGESTIONS = ["siem", "couriers", "formulate", "kazakh"] as const
const close = () => setAssistantOpen(false)

/** Лента сообщений, индикатор «печатает», подсказки и поле ввода. Грузится, только когда панель открыта. */
export function ChatPanel() {
  const { t, locale } = useI18n()
  const { messages, pending } = useAssistant()
  const [text, setText] = useState("")
  const listRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  // панель открылась (чанк подгрузился) — фокус в поле ввода
  useEffect(() => {
    inputRef.current?.focus()
  }, [])

  // новое сообщение или «печатает» — прокрутка вниз
  useEffect(() => {
    const el = listRef.current
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" })
  }, [messages.length, pending])

  function submit(e?: FormEvent) {
    e?.preventDefault()
    if (!text.trim() || pending) return
    sendToAssistant(text, locale)
    setText("")
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault()
      submit()
    }
  }

  const lastId = messages.at(-1)?.id

  return (
    <>
      <div ref={listRef} role="log" aria-live="polite" aria-relevant="additions" className="flex-1 overflow-y-auto px-4 py-4">
        {messages.length === 0 ? (
          <div className="flex flex-col gap-4">
            <p className="text-sm leading-relaxed text-muted-foreground">{t("assistant.empty")}</p>
            <ul className="flex flex-col items-start gap-2">
              {SUGGESTIONS.map((id) => (
                <li key={id}>
                  <button
                    type="button"
                    lang={id === "kazakh" ? "kk" : undefined}
                    onClick={() => sendToAssistant(t(`assistant.suggestions.${id}`), locale)}
                    className="rounded-full border bg-card px-3.5 py-2 text-left text-sm font-medium transition-colors hover:border-primary/40 hover:text-brand focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
                  >
                    {t(`assistant.suggestions.${id}`)}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <ol className="flex flex-col gap-4">
            {messages.map((m) => (
              <MessageItem key={m.id} message={m} isLast={m.id === lastId} />
            ))}
          </ol>
        )}
        {pending ? <Typing /> : null}
      </div>

      <form onSubmit={submit} className="shrink-0 border-t border-border/70 p-3">
        <div className="flex items-end gap-2 rounded-lg border border-input bg-background p-1.5 focus-within:border-ring focus-within:ring-3 focus-within:ring-ring/50">
          <label htmlFor="assistant-input" className="sr-only">
            {t("assistant.placeholder")}
          </label>
          <textarea
            ref={inputRef}
            id="assistant-input"
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder={t("assistant.placeholder")}
            rows={1}
            maxLength={2000}
            enterKeyHint="send"
            className="field-sizing-content max-h-36 min-h-9 flex-1 resize-none bg-transparent px-2 py-1.5 text-sm leading-relaxed placeholder:text-muted-foreground/80 focus:outline-none"
          />
          <Button type="submit" size="icon" aria-label={t("assistant.send")} disabled={!text.trim() || pending} className="size-9 shrink-0 rounded-md">
            <ArrowUp aria-hidden className="size-4.5" />
          </Button>
        </div>
      </form>
    </>
  )
}

function MessageItem({ message: m, isLast }: { message: ChatMessage; isLast: boolean }) {
  const { t, locale, industry } = useI18n()
  if (m.role === "user") {
    return (
      <li className="flex justify-end">
        <p className="max-w-[85%] rounded-2xl rounded-br-md bg-primary px-3.5 py-2 text-sm leading-relaxed whitespace-pre-wrap text-primary-foreground">
          <span className="sr-only">{t("assistant.you")}: </span>
          {m.text}
        </p>
      </li>
    )
  }
  if (m.error) {
    return (
      <li role="alert" className="flex flex-col items-start gap-2 rounded-lg border border-danger/30 bg-danger-soft p-3 text-sm">
        <p>{t("assistant.error")}</p>
        {isLast ? (
          <Button type="button" variant="outline" className="h-8 bg-card px-3" onClick={() => retryAssistant(locale)}>
            <RotateCcw aria-hidden data-icon="inline-start" />
            {t("assistant.retry")}
          </Button>
        ) : null}
      </li>
    )
  }
  return (
    <li className="flex flex-col gap-2.5">
      <div className="max-w-[92%] rounded-2xl rounded-bl-md border border-border/80 bg-card px-3.5 py-2.5 text-sm leading-relaxed shadow-xs">
        <span className="sr-only">{t("assistant.bot")}: </span>
        <ChatText text={m.text} onNavigate={close} />
      </div>
      {m.notice ? (
        <p className="flex items-start gap-1.5 text-xs text-warning">
          <TriangleAlert aria-hidden className="mt-px size-3.5 shrink-0" />
          {t(`assistant.notice.${m.notice}`)}
        </p>
      ) : null}
      {m.experts?.length ? (
        <ul className="flex flex-col gap-2">
          {m.experts.map((e) => (
            <ExpertChatCard key={e.id} expert={e} />
          ))}
        </ul>
      ) : null}
      {isLast && m.options?.length ? (
        <ul className="flex flex-wrap gap-1.5">
          {m.options.map((o) => {
            const label = o.kind === "industry" ? industry(o.label) : o.label
            return (
              <li key={o.value}>
                <button
                  type="button"
                  onClick={() => sendToAssistant(label, locale, o.value)}
                  className="rounded-full border border-primary/25 bg-brand-soft px-3 py-1.5 text-[13px] font-medium text-brand transition-colors hover:border-primary/50 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
                >
                  {label}
                </button>
              </li>
            )
          })}
        </ul>
      ) : null}
    </li>
  )
}

/** Эксперт прямо в чате — только из результатов поиска: id, совпадение, первая причина, «Подробнее», «В шорт-лист». */
function ExpertChatCard({ expert: e }: { expert: AssistantExpert }) {
  const { t, locale, industry } = useI18n()
  const href = expertHref(locale, e.id, { query: e.query })
  return (
    <li className="rounded-lg border border-border/80 bg-card p-3 shadow-xs">
      <div className="flex items-start gap-3">
        <ExpertAvatar initials={e.initials} color={e.avatar_color} className="size-10 rounded-md text-sm" />
        <div className="min-w-0 flex-1">
          <Link href={href} onClick={close} className="font-heading text-[15px] leading-snug font-bold hover:underline">
            {e.name}
          </Link>
          <p className="truncate text-xs text-muted-foreground">
            {e.id}, {e.title}
          </p>
          <p className="truncate text-xs text-muted-foreground">
            {industry(e.industry)}
            {e.city ? `, ${e.city}` : ""}
          </p>
        </div>
        {e.match_percent != null ? (
          <p className="shrink-0 text-right font-heading leading-none">
            <span className="text-xl font-extrabold tabular-nums">{e.match_percent}</span>
            <span className="ml-0.5 text-xs font-bold text-muted-foreground">%</span>
          </p>
        ) : null}
      </div>
      {e.reasons[0] ? <p className="mt-2 line-clamp-3 text-[13px] leading-snug text-foreground/85">{e.reasons[0]}</p> : null}
      <div className="mt-2.5 flex flex-wrap gap-2">
        <Button asChild variant="outline" className="h-8 px-3 text-[13px]">
          <Link href={href} onClick={close}>
            {t("assistant.details")}
            <span className="sr-only">: {e.name}</span>
          </Link>
        </Button>
        <ShortlistToggle
          className="h-8 px-3 text-[13px] sm:px-3"
          snapshot={{
            id: e.id,
            name: e.name,
            initials: e.initials,
            avatar_color: e.avatar_color,
            title: e.title,
            industry: e.industry,
            ...(e.query ? { query: e.query, match_percent: e.match_percent ?? undefined, reasons: e.reasons } : {}),
          }}
        />
      </div>
    </li>
  )
}

function Typing() {
  const { t } = useI18n()
  return (
    <div className="mt-4 inline-flex items-center gap-1 rounded-2xl rounded-bl-md border border-border/80 bg-card px-3.5 py-3" role="status">
      <span className="sr-only">{t("assistant.typing")}</span>
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          aria-hidden
          className={cn("size-1.5 animate-bounce rounded-full bg-muted-foreground/60")}
          style={{ animationDelay: `${i * 150}ms` }}
        />
      ))}
    </div>
  )
}
