import { getMetrics, getMetricsHistory, getStats, type MetricsReport, type MetricsSnapshot } from "./api"
import { createBaseResource, createResource } from "./resource"

/** Статистика выбранной базы для дашборда (база подставляется сама). */
export const statsResource = createBaseResource((base: string) => getStats(base, 5), 8)

/** Текущий отчёт и история «было → стало» — одним запросом пары (страница /metrics). */
export const metricsResource = createResource(
  async (): Promise<{ report: MetricsReport; history: MetricsSnapshot[] }> => {
    const [report, history] = await Promise.all([getMetrics(), getMetricsHistory()])
    return { report, history: history.snapshots }
  },
  1,
)
