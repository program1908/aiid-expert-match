"use client"

import { cn } from "cn"
import { Bookmark, BookmarkCheck } from "lucide-react"

import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/provider"
import { toggleShortlist, useInShortlist, type ShortlistItem } from "@/lib/shortlist"

/** «В шорт-лист» / «В шорт-листе» — в карточке выдачи и в профиле. Сохраняется снимок: кто и почему подходит. */
export function ShortlistToggle({ snapshot, className }: { snapshot: Omit<ShortlistItem, "added_at">; className?: string }) {
  const { t } = useI18n()
  const inList = useInShortlist(snapshot.id)
  return (
    <Button
      type="button"
      variant="outline"
      aria-pressed={inList}
      title={inList ? t("results.shortlistRemoveHint") : undefined}
      onClick={() => toggleShortlist(snapshot)}
      className={cn("h-9 px-3 sm:px-3.5", inList && "border-primary/30 bg-brand-soft text-brand hover:bg-brand-soft hover:text-brand", className)}
    >
      {inList ? <BookmarkCheck aria-hidden data-icon="inline-start" /> : <Bookmark aria-hidden data-icon="inline-start" />}
      {inList ? t("results.shortlistRemove") : t("results.shortlistAdd")}
    </Button>
  )
}
