"use client"

import { useSyncExternalStore } from "react"
import { Bar, BarChart, CartesianGrid, Rectangle, Tooltip, XAxis, YAxis, type BarShapeProps, type TooltipContentProps, type YAxisTickContentProps } from "recharts"

import { useI18n } from "@/i18n/provider"
import type { AvailabilityCode, IndustryStats } from "@/lib/api"
import { formatNumber, formatPercent } from "@/lib/format"

import { AVAIL_CODES, AVAIL_FILL } from "./stat-tiles"
import { SectionHead } from "./top-skills"

type Row = { industry: string; label: string; count: number } & Record<AvailabilityCode, number>

const ROW_H = 38 // высота строки; сама полоса — 18 px (≤ 24 px по спецификации меток)
const AXIS_H = 28 // полоса подписей оси X внутри высоты контейнера, без вложенной прокрутки
const SWATCH: Record<AvailabilityCode, string> = { free: "bg-viz-free", partial: "bg-viz-partial", busy: "bg-viz-busy" }

function subscribeWide(cb: () => void) {
  const mq = window.matchMedia("(min-width: 640px)")
  mq.addEventListener("change", cb)
  return () => mq.removeEventListener("change", cb)
}
const useWide = () =>
  useSyncExternalStore(
    subscribeWide,
    () => window.matchMedia("(min-width: 640px)").matches,
    () => true,
  )

/**
 * Занятость по отраслям: горизонтальные полосы с накоплением (recharts). Между частями — зазор цвета карточки,
 * скругление 4 px только у конца строки. Подсказка — по строке (мышь и клавиатура, accessibilityLayer),
 * та же информация — в таблице под графиком.
 */
export function AvailabilityByIndustry({ industries }: { industries: IndustryStats[] }) {
  const { t, locale, industry } = useI18n()
  const wide = useWide()
  const rows: Row[] = industries.map((i) => ({
    industry: i.industry,
    label: industry(i.industry),
    count: i.count,
    free: i.free,
    partial: i.partial,
    busy: i.busy,
  }))
  const yWidth = wide ? 196 : 128
  // круглые деления оси: шаг 5 (для своей большой базы — 10, 20, 50…), без «0 / 7 / 14 / 21»
  const max = Math.max(1, ...rows.map((r) => r.count))
  const step = [5, 10, 20, 50, 100, 200, 500, 1000].find((s) => max / s <= 6) ?? Math.ceil(max / 6)
  const ticks = Array.from({ length: Math.ceil(max / step) + 1 }, (_, i) => i * step)

  return (
    <section aria-labelledby="by-industry" className="rounded-lg border border-border/80 bg-card p-5 shadow-soft">
      <SectionHead id="by-industry" title={t("dashboard.byIndustry.title")} subtitle={t("dashboard.byIndustry.subtitle")} />
      <ul className="mt-4 flex flex-wrap gap-x-5 gap-y-1.5 text-sm" aria-hidden>
        {AVAIL_CODES.map((code) => (
          <li key={code} className="flex items-center gap-1.5">
            <span className={`size-2.5 rounded-[3px] ${SWATCH[code]}`} />
            {t(`dashboard.availability.${code}`)}
          </li>
        ))}
      </ul>
      {/*
        Фокус клавиатуры получает сам svg (accessibilityLayer), подсказка — как при наведении. Recharts понимает
        только ←/→, а у вертикальной раскладки направление обратное (← — вниз), поэтому ↓/↑ переводятся в них:
        строки перебираются так, как видны на экране.
      */}
      <div
        className="mt-3 w-full [&_.recharts-surface]:rounded-md [&_.recharts-surface]:outline-none [&_.recharts-surface:focus-visible]:outline-2 [&_.recharts-surface:focus-visible]:outline-offset-4 [&_.recharts-surface:focus-visible]:outline-ring [&_.recharts-surface:focus-visible]:outline-solid"
        style={{ height: rows.length * ROW_H + AXIS_H }}
        onKeyDownCapture={(e) => {
          const key = e.key === "ArrowDown" ? "ArrowLeft" : e.key === "ArrowUp" ? "ArrowRight" : null
          if (!key || !(e.target instanceof SVGSVGElement)) return
          e.preventDefault()
          e.stopPropagation()
          e.target.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }))
        }}
      >
        <BarChart
          data={rows}
          layout="vertical"
          responsive
          style={{ width: "100%", height: "100%" }}
          margin={{ top: 0, right: 12, bottom: 0, left: 0 }}
          barSize={18}
          title={t("dashboard.byIndustry.chartLabel")}
        >
          <CartesianGrid horizontal={false} stroke="var(--border)" />
          <XAxis
            type="number"
            domain={[0, ticks.at(-1) ?? max]}
            ticks={ticks}
            allowDecimals={false}
            axisLine={false}
            tickLine={false}
            tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
            height={AXIS_H}
          />
          <YAxis
            type="category"
            dataKey="label"
            width={yWidth}
            axisLine={false}
            tickLine={false}
            interval={0}
            tick={(p: YAxisTickContentProps) => <WrappedTick {...p} width={yWidth} />}
          />
          <Tooltip
            cursor={{ fill: "var(--muted)", opacity: 0.7 }}
            isAnimationActive={false}
            content={(p: TooltipContentProps) => <RowTooltip {...p} />}
          />
          {AVAIL_CODES.map((code) => (
            <Bar
              key={code}
              dataKey={code}
              name={t(`dashboard.availability.${code}`)}
              stackId="availability"
              fill={AVAIL_FILL[code]}
              stroke="var(--card)"
              strokeWidth={2}
              shape={(props: BarShapeProps) => <RowEnd {...props} code={code} />}
              activeBar={false}
            />
          ))}
        </BarChart>
      </div>

      <details className="group mt-4 border-t border-border/70 pt-3">
        <summary className="w-fit cursor-pointer rounded-sm text-sm font-medium text-brand hover:underline focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none">
          {t("dashboard.byIndustry.showTable")}
        </summary>
        <div tabIndex={0} role="region" aria-label={t("dashboard.byIndustry.table")} className="relative mt-3 overflow-x-auto rounded-md focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none">
          <table className="w-full min-w-120 text-sm">
            <thead>
              <tr className="border-b text-left text-xs text-muted-foreground">
                <th scope="col" className="py-2 pr-3 font-medium">
                  {t("dashboard.byIndustry.industry")}
                </th>
                <th scope="col" className="px-3 py-2 text-right font-medium">
                  {t("dashboard.byIndustry.total")}
                </th>
                {AVAIL_CODES.map((code) => (
                  <th key={code} scope="col" className="px-3 py-2 text-right font-medium">
                    {t(`dashboard.availability.${code}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="tabular-nums">
              {rows.map((r) => (
                <tr key={r.industry} className="border-b border-border/60 last:border-0">
                  <th scope="row" className="py-2 pr-3 text-left font-medium">
                    {r.label}
                  </th>
                  <td className="px-3 py-2 text-right font-semibold">{formatNumber(locale, r.count)}</td>
                  {AVAIL_CODES.map((code) => (
                    <td key={code} className="px-3 py-2 text-right">
                      {formatNumber(locale, r[code])}
                      <span className="ml-1.5 text-xs text-muted-foreground">{formatPercent(locale, r.count ? r[code] / r.count : 0)}</span>
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  )
}

/** Часть строки: скругляется только последняя непустая — конец данных; у оси угол прямой. */
function RowEnd({ code, ...props }: BarShapeProps & { code: AvailabilityCode }) {
  const row = props.payload as Row | undefined
  const last = row ? [...AVAIL_CODES].reverse().find((c) => row[c] > 0) : undefined
  return <Rectangle {...props} radius={code === last ? [0, 4, 4, 0] : 0} />
}

const TICK_FONT_PX = 12
const TICK_GAP = 8 // от подписи до начала полос
let measureCtx: CanvasRenderingContext2D | null | undefined

/** Ширина строки тем же шрифтом, что у подписи (canvas measureText); без canvas — с запасом по 7,6 px на символ. */
function textWidth(text: string): number {
  if (measureCtx === undefined) {
    measureCtx = document.createElement("canvas").getContext("2d")
    if (measureCtx) measureCtx.font = `${TICK_FONT_PX}px ${getComputedStyle(document.body).fontFamily}`
  }
  return measureCtx ? measureCtx.measureText(text).width : text.length * 7.6
}

/** Обрезка строки по ширине с многоточием. */
function fit(text: string, max: number): string {
  if (textWidth(text) <= max) return text
  let s = text
  while (s.length > 1 && textWidth(`${s}…`) > max) s = s.slice(0, -1)
  return `${s.trimEnd()}…`
}

/**
 * Подпись отрасли у оси Y: перенос по словам в 2 строки по настоящей ширине текста, лишнее — многоточием
 * (полное имя — в title, подсказке и таблице). Подпись никогда не выходит за левый край графика.
 */
function WrappedTick({ x, y, payload, width }: YAxisTickContentProps & { width: number }) {
  const label = String(payload.value ?? "")
  // x — правый край подписи от левого края графика (recharts вычитает отступ деления), левее нуля текст обрежется
  const max = Math.min(width, Number(x)) - TICK_GAP - 2
  const lines: string[] = []
  let cur = ""
  for (const word of label.split(/\s+/)) {
    const next = cur ? `${cur} ${word}` : word
    if (!cur || textWidth(next) <= max) cur = next
    else {
      lines.push(cur)
      cur = word
    }
  }
  if (cur) lines.push(cur)
  const shown = lines.length > 2 ? [lines[0], lines.slice(1).join(" ")] : lines
  const fitted = shown.map((line) => fit(line, max))
  const dy0 = fitted.length === 1 ? 4 : -3
  return (
    <text x={Number(x) - TICK_GAP} y={Number(y)} textAnchor="end" fill="var(--foreground)" fontSize={TICK_FONT_PX}>
      <title>{label}</title>
      {fitted.map((line, i) => (
        <tspan key={i} x={Number(x) - TICK_GAP} dy={i === 0 ? dy0 : 14}>
          {line}
        </tspan>
      ))}
    </text>
  )
}

/** Подсказка по строке: значения впереди (крупно), названия — за ними; ключ серии — короткий штрих её цвета. */
function RowTooltip({ active, payload }: TooltipContentProps) {
  const { t, locale } = useI18n()
  const row = payload?.[0]?.payload as Row | undefined
  if (!active || !row) return null
  return (
    <div className="min-w-48 rounded-md border border-border bg-popover px-3 py-2.5 text-sm text-popover-foreground shadow-lift">
      <p className="font-semibold">{row.label}</p>
      <ul className="mt-1.5 flex flex-col gap-1">
        {AVAIL_CODES.map((code) => (
          <li key={code} className="flex items-center gap-2">
            <span aria-hidden className="h-0.75 w-3 rounded-full" style={{ background: AVAIL_FILL[code] }} />
            <span className="font-semibold tabular-nums">{formatNumber(locale, row[code])}</span>
            <span className="text-muted-foreground">
              {t(`dashboard.availability.${code}`)}, {formatPercent(locale, row.count ? row[code] / row.count : 0)}
            </span>
          </li>
        ))}
      </ul>
      <p className="mt-1.5 border-t border-border/70 pt-1.5 text-muted-foreground">
        {t("dashboard.byIndustry.total")}: <span className="font-semibold text-foreground tabular-nums">{formatNumber(locale, row.count)}</span>
      </p>
    </div>
  )
}
