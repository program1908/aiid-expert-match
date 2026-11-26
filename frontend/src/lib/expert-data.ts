import { ApiError, getExpert, listExperts, type AvailabilityCode, type ExpertDetail, type ExpertSort } from "./api"
import { CATALOG_PAGE_SIZE } from "./catalog-state"
import { createBaseResource } from "./resource"

/** Профиль эксперта в выбранной базе: [id, запрос или null]. */
export const expertResource = createBaseResource((base: string, id: string, query: string | null) => getExpert(id, query, base), 30)

/** Страница каталога выбранной базы: [поиск, отрасль, занятость, сортировка, страница]. */
export const catalogResource = createBaseResource(
  (base: string, q: string, industry: string | null, availability: AvailabilityCode | null, sort: ExpertSort, page: number) =>
    listExperts({ base, q, industry, availability, sort, page, page_size: CATALOG_PAGE_SIZE }),
  40,
)

/**
 * Профили всех экспертов шорт-листа под один запрос (для сравнения и экспорта): запросы параллельно.
 * Эксперта, которого больше нет в базе (404), заменяет null; сервер недоступен или базы нет — ошибка всего списка.
 */
export const shortlistResource = createBaseResource(
  (base: string, ids: string[], query: string | null): Promise<(ExpertDetail | null)[]> =>
    Promise.all(
      ids.map((id) =>
        getExpert(id, query, base).catch((err: unknown) => {
          if (err instanceof ApiError && err.status === 404 && !err.code) return null
          throw err
        }),
      ),
    ),
  10,
)
