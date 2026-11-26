"use client"

import Link from "next/link"
import type { ReactNode } from "react"

/**
 * Безопасный мини-Markdown ответа ассистента: абзацы, списки, **жирный** и ссылки. Ссылки — только внутренние
 * (путь от корня сайта, например /ru/experts/E011?q=…): внешние адреса показываются текстом. HTML не вставляется.
 */
const INLINE = /\[([^\]]+)\]\(([^)\s]+)\)|\*\*([^*]+)\*\*/g
const LIST_ITEM = /^\s*(?:[-*•]|\d+[.)])\s+/

function inline(text: string, onNavigate: () => void, keyBase: string): ReactNode[] {
  const out: ReactNode[] = []
  let last = 0
  for (const m of text.matchAll(INLINE)) {
    const start = m.index ?? 0
    if (start > last) out.push(text.slice(last, start))
    const key = `${keyBase}-${start}`
    if (m[3] !== undefined) {
      out.push(
        <strong key={key} className="font-semibold">
          {m[3]}
        </strong>,
      )
    } else if (m[2].startsWith("/") && !m[2].startsWith("//")) {
      out.push(
        <Link key={key} href={m[2]} onClick={onNavigate} className="font-semibold text-brand underline underline-offset-2 hover:no-underline">
          {m[1]}
        </Link>,
      )
    } else {
      out.push(m[1])
    }
    last = start + m[0].length
  }
  if (last < text.length) out.push(text.slice(last))
  return out
}

export function ChatText({ text, onNavigate }: { text: string; onNavigate: () => void }) {
  const blocks = text.trim().split(/\n\s*\n/)
  return (
    <div className="space-y-2.5">
      {blocks.map((block, b) => {
        const lines = block.split("\n").filter((l) => l.trim())
        if (lines.length && lines.every((l) => LIST_ITEM.test(l))) {
          const ordered = /^\s*\d/.test(lines[0])
          const Tag = ordered ? "ol" : "ul"
          return (
            <Tag key={b} className={ordered ? "list-decimal space-y-1 pl-5" : "list-disc space-y-1 pl-5"}>
              {lines.map((l, i) => (
                <li key={i}>{inline(l.replace(LIST_ITEM, ""), onNavigate, `${b}-${i}`)}</li>
              ))}
            </Tag>
          )
        }
        return (
          <p key={b}>
            {lines.map((l, i) => (
              <span key={i}>
                {i ? <br /> : null}
                {inline(l.replace(/^#{1,6}\s+/, ""), onNavigate, `${b}-${i}`)}
              </span>
            ))}
          </p>
        )
      })}
    </div>
  )
}
