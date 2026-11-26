import { cn } from "cn"
import { Archive, ArrowRight, Monitor, Search, Server, Sparkles, TriangleAlert, type LucideIcon } from "lucide-react"
import Link from "next/link"
import type { ReactNode } from "react"

import { Button } from "@/components/ui/button"
import { getI18n } from "@/i18n/dictionaries"
import type { Translate } from "@/i18n/translate"
import { formatNumber, formatPercent } from "@/lib/format"
import { href } from "@/lib/nav"

/**
 * Пример — настоящий ответ API на запрос SIEM (демо-база): разбор требований и первый пункт обоснования
 * у лучшего эксперта. Это данные, а не текст интерфейса: остаются по-русски на любом языке страницы.
 */
const EXAMPLE = {
  query: "Нужен эксперт по кибербезопасности банков, желательно с опытом внедрения SIEM",
  concepts: [
    { from: "кибербезопасности", to: "кибербезопасность", context: false },
    { from: "SIEM", to: "SIEM", context: false },
    { from: "банков", to: "финансы и банки", context: true },
  ],
  reason: "Совпадают навыки «кибербезопасность», «SIEM»; «внедрения» упоминается в опыте. Закрыто 2 из 2 ключевых требований.",
}

/** Веса сигналов из src/config.py и правило B3 (src/search.effective_weights). */
const SIGNALS = ["bm25", "char", "semantic"] as const
const WEIGHTS = { ru: [0.1, 0.45, 0.45], other: [0.18, 0, 0.82] }
const SIGNAL_FILL = ["bg-viz-sig-1", "bg-viz-sig-2", "bg-viz-sig-3"]
// текст на заливке по WCAG AA: на бирюзовом белый — 3,7:1, тёмный — 5,1:1; на индиго и розовом белый ≥ 4,6:1
const SIGNAL_TEXT = ["text-white", "text-[#0f1222]", "text-white"]

const LICENSES: { license: string; libs: string[] }[] = [
  {
    license: "MIT",
    libs: ["Next.js", "React", "Tailwind CSS", "shadcn/ui", "Radix UI", "framer-motion", "recharts", "next-themes", "FastAPI", "pydantic", "model2vec", "plotly"],
  },
  { license: "Apache-2.0", libs: ["anthropic", "rank-bm25", "streamlit", "python-multipart", "class-variance-authority"] },
  { license: "BSD-3-Clause", libs: ["pandas", "numpy", "scikit-learn", "uvicorn"] },
  { license: "ISC", libs: ["lucide-react"] },
]

export async function About() {
  const { t, locale } = await getI18n()
  const parts: { key: "ui" | "api" | "engine" | "ai" | "legacy"; icon: LucideIcon }[] = [
    { key: "ui", icon: Monitor },
    { key: "api", icon: Server },
    { key: "engine", icon: Search },
    { key: "ai", icon: Sparkles },
    { key: "legacy", icon: Archive },
  ]
  const w = (v: number) => formatNumber(locale, v, 2)

  return (
    <div className="flex flex-col gap-14">
      {/* ---------------------------------------------------------------- схема поиска */}
      <section aria-labelledby="pipeline" className="flex flex-col gap-5">
        <Head id="pipeline" title={t("about.pipeline.title")} subtitle={t("about.pipeline.subtitle")} />
        <figure className="rounded-lg border border-border/80 bg-card px-5 py-4 shadow-soft">
          <figcaption className="text-xs font-medium text-muted-foreground">{t("about.pipeline.example")}</figcaption>
          <blockquote lang="ru" className="mt-1 font-heading text-lg leading-snug font-semibold sm:text-xl">
            «{EXAMPLE.query}»
          </blockquote>
        </figure>

        <ol className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <Step n={1} title={t("about.pipeline.s1.title")} text={t("about.pipeline.s1.text")}>
            <ul lang="ru" className="flex flex-col gap-2.5">
              {EXAMPLE.concepts.map((c) => (
                <li key={c.from} className="text-[13px] leading-snug">
                  <span className="rounded-md bg-card px-1.5 py-0.5 font-medium shadow-xs">«{c.from}»</span>
                  <span className="mt-1 flex flex-wrap items-center gap-x-1.5">
                    <ArrowRight aria-hidden className="size-3.5 shrink-0 text-muted-foreground" />
                    <span className="font-semibold text-brand">{c.to}</span>
                    {c.context ? (
                      <span lang={locale === "kz" ? "kk" : locale} className="text-xs text-muted-foreground">
                        ({t("about.pipeline.context")})
                      </span>
                    ) : null}
                  </span>
                </li>
              ))}
            </ul>
          </Step>

          <Step n={2} title={t("about.pipeline.s2.title")} text={t("about.pipeline.s2.text")}>
            <WeightsBar label={t("about.pipeline.s2.weightsRu")} weights={WEIGHTS.ru} t={t} format={w} />
            <WeightsBar label={t("about.pipeline.s2.weightsOther")} weights={WEIGHTS.other} t={t} format={w} className="mt-3" />
            <table className="mt-3 w-full text-xs tabular-nums">
              <caption className="sr-only">{t("about.pipeline.s2.title")}</caption>
              <thead>
                <tr className="text-muted-foreground">
                  <th scope="col" className="pb-1 text-left font-normal">
                    <span className="sr-only">{t("about.pipeline.s2.title")}</span>
                  </th>
                  <th scope="col" className="pb-1 text-right font-normal">
                    RU
                  </th>
                  <th scope="col" className="pb-1 text-right font-normal">
                    KZ / EN
                  </th>
                </tr>
              </thead>
              <tbody>
                {SIGNALS.map((s, i) => (
                  <tr key={s}>
                    <th scope="row" className="py-0.5 text-left font-medium">
                      <span aria-hidden className={cn("mr-1.5 inline-block size-2.5 rounded-[3px] align-[-1px]", SIGNAL_FILL[i])} />
                      {t(`about.pipeline.s2.${s}`)}
                    </th>
                    <td className="py-0.5 text-right">{w(WEIGHTS.ru[i])}</td>
                    <td className="py-0.5 text-right">{w(WEIGHTS.other[i])}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-2 text-xs leading-relaxed text-muted-foreground">{t("about.pipeline.s2.weightsNote")}</p>
          </Step>

          <Step n={3} title={t("about.pipeline.s3.title")} text={t("about.pipeline.s3.text")}>
            <p className="text-xs font-medium text-muted-foreground">{t("about.pipeline.s3.exampleLabel")}</p>
            <p className="mt-1 text-[15px] font-semibold tabular-nums">
              {t("about.pipeline.s3.exampleText", {
                match: formatPercent(locale, 0.96),
                factor: formatNumber(locale, 0.93, 2),
                final: formatPercent(locale, Math.round(0.96 * 0.93 * 100) / 100),
              })}
            </p>
          </Step>

          <Step n={4} title={t("about.pipeline.s4.title")} text={t("about.pipeline.s4.text")}>
            <p className="text-xs font-medium text-muted-foreground">{t("about.pipeline.s4.exampleLabel")}</p>
            <blockquote lang="ru" className="mt-1 border-l-2 border-primary/40 pl-3 text-[13px] leading-relaxed">
              {EXAMPLE.reason}
            </blockquote>
          </Step>
        </ol>
      </section>

      {/* ---------------------------------------------------------------- состав */}
      <section aria-labelledby="parts" className="flex flex-col gap-5">
        <Head id="parts" title={t("about.parts.title")} />
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
          {parts.map(({ key, icon: Icon }) => (
            <li key={key} className="rounded-lg border border-border/80 bg-card p-5 shadow-soft">
              <span className="grid size-9 place-items-center rounded-md bg-brand-soft text-brand">
                <Icon aria-hidden className="size-4.5" />
              </span>
              <h3 className="mt-3 text-base font-bold">{t(`about.parts.${key}.title`)}</h3>
              <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">{t(`about.parts.${key}.text`)}</p>
            </li>
          ))}
        </ul>
      </section>

      {/* ---------------------------------------------------------------- данные и ограничения */}
      <div className="grid gap-4 lg:grid-cols-2">
        <section aria-labelledby="synthetic" className="rounded-lg border border-warning/30 bg-warning-soft p-5">
          <h2 id="synthetic" className="text-xl font-bold">
            {t("about.synthetic.title")}
          </h2>
          <p className="mt-2 text-sm leading-relaxed">{t("about.synthetic.text")}</p>
          <p className="mt-2 text-sm leading-relaxed">{t("about.synthetic.contacts")}</p>
        </section>
        <section aria-labelledby="limits" className="rounded-lg border border-border/80 bg-card p-5 shadow-soft">
          <h2 id="limits" className="text-xl font-bold">
            {t("about.limits.title")}
          </h2>
          <ul className="mt-2 flex flex-col gap-2 text-sm leading-relaxed">
            {(["data", "misses", "model", "kz"] as const).map((k) => (
              <li key={k} className="flex gap-2">
                <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
                {t(`about.limits.${k}`)}
              </li>
            ))}
          </ul>
        </section>
      </div>

      {/* ---------------------------------------------------------------- лицензии */}
      <section aria-labelledby="licenses" className="flex flex-col gap-5">
        <Head id="licenses" title={t("about.licenses.title")} />
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
          <dl className="flex flex-col gap-3 rounded-lg border border-border/80 bg-card p-5 text-sm shadow-soft">
            <License name={t("about.licenses.code")} value="MIT (LICENSE)" />
            <License name={t("about.licenses.model")} value="MIT" />
            <License name={t("about.licenses.fonts")} value="SIL OFL 1.1" />
          </dl>
          <div className="rounded-lg border border-border/80 bg-card p-5 shadow-soft">
            <h3 className="text-sm font-medium text-muted-foreground">{t("about.licenses.libs")}</h3>
            <dl className="mt-3 flex flex-col gap-2.5 text-sm">
              {LICENSES.map((g) => (
                <div key={g.license} className="grid grid-cols-1 gap-1 sm:grid-cols-[8.5rem_minmax(0,1fr)] sm:gap-3">
                  <dt className="font-semibold">{g.license}</dt>
                  <dd className="text-foreground/85">{g.libs.join(", ")}</dd>
                </div>
              ))}
            </dl>
            <p className="mt-4 text-xs text-muted-foreground">{t("about.licenses.checked")}</p>
          </div>
        </div>
      </section>

      <div className="flex flex-wrap gap-3">
        <Button asChild className="h-11 px-5">
          <Link href={href(locale)}>
            <Search aria-hidden data-icon="inline-start" />
            {t("about.toSearch")}
          </Link>
        </Button>
        <Button asChild variant="outline" className="h-11 px-5">
          <Link href={href(locale, "/metrics")}>{t("about.toMetrics")}</Link>
        </Button>
      </div>
    </div>
  )
}

function Head({ id, title, subtitle }: { id: string; title: string; subtitle?: string }) {
  return (
    <div className="max-w-3xl">
      <h2 id={id} className="text-2xl font-bold">
        {title}
      </h2>
      {subtitle ? <p className="mt-1 text-sm leading-relaxed text-muted-foreground">{subtitle}</p> : null}
    </div>
  )
}

/** Шаг схемы: номер (это последовательность), что делает, и что происходит с примером. */
function Step({ n, title, text, children }: { n: number; title: string; text: string; children: ReactNode }) {
  return (
    <li className="flex flex-col rounded-lg border border-border/80 bg-card p-5 shadow-soft">
      <p className="flex items-center gap-2.5">
        <span aria-hidden className="grid size-7 shrink-0 place-items-center rounded-full bg-primary text-sm font-bold text-primary-foreground">
          {n}
        </span>
        <span className="font-heading text-lg font-bold">{title}</span>
      </p>
      <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{text}</p>
      <div className="mt-4 rounded-md bg-muted/70 p-3.5">{children}</div>
    </li>
  )
}

/** Веса одной полосой (высокая сегментная): доля подписана внутри, если помещается; все числа — в таблице ниже. */
function WeightsBar({
  label,
  weights,
  t,
  format,
  className,
}: {
  label: string
  weights: number[]
  t: Translate
  format: (v: number) => string
  className?: string
}) {
  const aria = `${label}: ${SIGNALS.map((s, i) => `${t(`about.pipeline.s2.${s}`)} ${format(weights[i])}`).join(", ")}`
  return (
    <div className={className}>
      <p className="text-xs font-medium text-muted-foreground">{label}</p>
      <div role="img" aria-label={aria} className="mt-1 flex h-7 gap-0.5">
        {weights.map((v, i) =>
          v > 0 ? (
            <div
              key={SIGNALS[i]}
              className={cn("flex items-center rounded-[4px] pl-2 text-xs font-semibold whitespace-nowrap", SIGNAL_FILL[i], SIGNAL_TEXT[i])}
              style={{ width: `${v * 100}%` }}
            >
              {v >= 0.3 ? format(v) : null}
            </div>
          ) : null,
        )}
      </div>
    </div>
  )
}

function License({ name, value }: { name: string; value: string }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-muted-foreground">{name}</dt>
      <dd className="font-semibold">{value}</dd>
    </div>
  )
}
