import type { Locale } from "@/i18n/config"
import type { MetricSetKey, MetricVariant } from "@/lib/api"
import { formatNumber } from "@/lib/format"

export const SETS: MetricSetKey[] = ["reference", "dev", "control"]

/** Метрики доли 0..1 (Hit@3 = «Прошли», показывается как N из M). */
export type RateKey = "p3" | "r5" | "mrr" | "ndcg5"
export const RATES: RateKey[] = ["p3", "r5", "mrr", "ndcg5"]

export function fmt(locale: Locale, v: number, digits = 2): string {
  return formatNumber(locale, v, digits)
}

/** «+0,05» / «−0,01»: знак всегда, минус — типографский. */
export function signed(locale: Locale, d: number, digits = 2): string {
  const s = formatNumber(locale, Math.abs(d), digits)
  return `${d > 0 ? "+" : d < 0 ? "−" : "±"}${s}`
}

export function passedText(v: MetricVariant): string {
  return `${v.passed}/${v.total}`
}
