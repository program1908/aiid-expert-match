"use client"

import { cn } from "cn"
import { RotateCcw, Sparkles, WifiOff } from "lucide-react"
import dynamic from "next/dynamic"

import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { useI18n } from "@/i18n/provider"
import { useBaseState } from "@/lib/active-base"
import { resetAssistant, setAssistantOpen, useAssistant } from "@/lib/assistant-store"

// лента чата и поле ввода грузятся отдельным чанком — только когда панель открыли
const ChatPanel = dynamic(() => import("./chat-panel").then((m) => m.ChatPanel), {
  loading: () => <div className="flex-1" />,
})

/**
 * Плавающая кнопка «AI-ассистент» на всех страницах и выезжающая панель чата.
 * В шапке панели всегда видно, кто отвечает: «Claude» или «Офлайн-режим».
 */
export function AssistantLauncher() {
  const { t } = useI18n()
  const { open, mode, model, messages, pending } = useAssistant()
  // со своей базой пометка «данные синтетические» неверна — о базе говорит плашка под шапкой
  const { custom } = useBaseState()

  return (
    <Sheet open={open} onOpenChange={setAssistantOpen}>
      <SheetTrigger asChild>
        <Button
          className={cn(
            // телефон — круглая кнопка только с иконкой (подпись — для читалок экрана), с 640 px — с текстом
            "fixed right-4 bottom-4 z-30 size-12 gap-2 rounded-full p-0 text-[15px] font-semibold shadow-lift sm:right-6 sm:bottom-6 sm:w-auto sm:px-4",
            open && "invisible",
          )}
        >
          <Sparkles aria-hidden className="size-5" />
          <span className="hidden sm:inline">{t("assistant.open")}</span>
          <span className="sr-only sm:hidden">{t("assistant.open")}</span>
        </Button>
      </SheetTrigger>
      <SheetContent
        side="right"
        closeLabel={t("nav.close")}
        aria-describedby={undefined}
        // фокус ставит сама лента чата (поле ввода) после загрузки, а не Radix на крестик
        onOpenAutoFocus={(e) => e.preventDefault()}
        className="gap-0 p-0 data-[side=right]:w-full data-[side=right]:sm:max-w-md"
      >
        <header className="flex shrink-0 items-start gap-3 border-b border-border/70 py-3 pr-12 pl-4">
          <span className="mt-0.5 grid size-9 shrink-0 place-items-center rounded-md bg-brand-soft text-brand">
            <Sparkles aria-hidden className="size-5" />
          </span>
          <div className="min-w-0 flex-1">
            <SheetTitle className="text-base font-bold">{t("assistant.title")}</SheetTitle>
            <div className="mt-1 flex flex-wrap items-center gap-2">
              <ModeBadge mode={mode} model={model} />
              {custom ? null : <span className="text-xs text-muted-foreground">{t("assistant.synthetic")}</span>}
            </div>
          </div>
          {messages.length ? (
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label={t("assistant.clear")}
                  disabled={pending}
                  onClick={resetAssistant}
                  className="size-8 text-muted-foreground"
                >
                  <RotateCcw aria-hidden />
                </Button>
              </TooltipTrigger>
              <TooltipContent>{t("assistant.clear")}</TooltipContent>
            </Tooltip>
          ) : null}
        </header>
        {open ? <ChatPanel /> : null}
      </SheetContent>
    </Sheet>
  )
}

/** Явная метка режима: «Claude» (индиго) или «Офлайн-режим» (янтарный) с пояснением в подсказке. */
function ModeBadge({ mode, model }: { mode: "claude" | "offline" | null; model: string | null }) {
  const { t } = useI18n()
  if (!mode) return <span className="text-xs text-muted-foreground">{t("assistant.modeChecking")}</span>
  const claude = mode === "claude"
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          tabIndex={0}
          className={cn(
            "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs font-semibold focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
            claude ? "border-primary/25 bg-brand-soft text-brand" : "border-warning/30 bg-warning-soft text-warning",
          )}
        >
          {claude ? <Sparkles aria-hidden className="size-3" /> : <WifiOff aria-hidden className="size-3" />}
          {claude ? t("assistant.modeClaude") : t("assistant.modeOffline")}
        </span>
      </TooltipTrigger>
      <TooltipContent sideOffset={6} className="max-w-64">
        {claude ? t("assistant.modeClaudeHint", { model: model ?? "Claude" }) : t("assistant.modeOfflineHint")}
      </TooltipContent>
    </Tooltip>
  )
}
