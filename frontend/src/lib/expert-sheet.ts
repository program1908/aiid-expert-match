/**
 * Выезжающая панель профиля на странице поиска. Открытый эксперт живёт в адресе (?…&expert=E102):
 * «Назад» в браузере закрывает панель, ссылкой можно поделиться. Адрес меняется через history.pushState —
 * Next.js синхронизирует с ним useSearchParams без запроса к серверу.
 */
export const EXPERT_PARAM = "expert"

let pushedByUs = false

function urlWith(id: string | null): string {
  const p = new URLSearchParams(window.location.search)
  if (id) p.set(EXPERT_PARAM, id)
  else p.delete(EXPERT_PARAM)
  const qs = p.toString()
  return `${window.location.pathname}${qs ? `?${qs}` : ""}`
}

export function openExpertSheet(id: string) {
  window.history.pushState(null, "", urlWith(id))
  pushedByUs = true
}

/** Похожий эксперт внутри панели: подменяем запись истории, чтобы «Назад» и закрытие убирали панель целиком. */
export function switchExpertSheet(id: string) {
  window.history.replaceState(null, "", urlWith(id))
}

/** Закрыть: если панель открыли мы — шаг назад по истории (как кнопка «Назад»), иначе просто убрать параметр. */
export function closeExpertSheet() {
  if (pushedByUs) {
    pushedByUs = false
    window.history.back()
  } else {
    window.history.replaceState(null, "", urlWith(null))
  }
}

/** Панель закрылась не через closeExpertSheet (например, «Назад» в браузере). */
export function sheetClosedExternally() {
  pushedByUs = false
}

/** Клик без модификаторов — открыть панель; Ctrl/Cmd/Shift/средняя кнопка — обычная ссылка (новая вкладка/окно). */
export function isPlainClick(e: { button: number; metaKey: boolean; ctrlKey: boolean; shiftKey: boolean; altKey: boolean }) {
  return e.button === 0 && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey
}
