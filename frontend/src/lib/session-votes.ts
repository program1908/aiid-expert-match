import { useSyncExternalStore } from "react"

import { getActiveBase, useActiveBase } from "./active-base"

/**
 * Отметки 👍/👎 в этой вкладке — только в памяти, до перезагрузки страницы (как в legacy-версии):
 * 👎 скрывает эксперта из выдачи по этому запросу, 👍 помечает «подходит». На сервер уходит лишь отзыв
 * в журнал (/api/feedback), на ранжирование он не влияет — репетиции демо не портят выдачу.
 */
export type Votes = { hidden: readonly string[]; liked: readonly string[] }

const EMPTY: Votes = { hidden: [], liked: [] }
const votes = new Map<string, Votes>()
const listeners = new Set<() => void>()

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

/**
 * Отметки привязаны к базе и запросу (без учёта регистра и лишних пробелов), а не к фильтрам:
 * id экспертов в разных базах совпадают, скрытый в своей базе E011 не должен пропасть из демо-выдачи.
 */
function voteKey(base: string | undefined, query: string) {
  return `${base ?? ""}|${query.trim().toLowerCase().replace(/\s+/g, " ")}`
}

function update(query: string, fn: (v: Votes) => Votes) {
  const key = voteKey(getActiveBase(), query)
  votes.set(key, fn(votes.get(key) ?? EMPTY))
  for (const l of listeners) l()
}

// сортируем, чтобы exclude в запросе (и ключ кеша) не зависел от порядка нажатий
const add = (list: readonly string[], id: string) => (list.includes(id) ? list : [...list, id].sort())

export function useVotes(query: string): Votes {
  const base = useActiveBase()
  return useSyncExternalStore(
    subscribe,
    () => votes.get(voteKey(base, query)) ?? EMPTY,
    () => EMPTY,
  )
}

export function hideExpert(query: string, id: string) {
  update(query, (v) => ({ ...v, hidden: add(v.hidden, id) }))
}

export function likeExpert(query: string, id: string) {
  update(query, (v) => ({ ...v, liked: add(v.liked, id) }))
}

export function restoreHidden(query: string) {
  update(query, (v) => ({ ...v, hidden: [] }))
}
