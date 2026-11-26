import { cn } from "cn"

const Bar = ({ className }: { className?: string }) => <div className={cn("rounded-full bg-muted-foreground/15", className)} />

const TAG_WIDTHS = ["w-24", "w-16", "w-28", "w-20", "w-14"]

/** Заглушка выдачи на время поиска: те же размеры, что у карточек, чтобы страница не прыгала. */
export function ResultsSkeleton({ count }: { count: number }) {
  return (
    <div aria-hidden className="flex animate-pulse flex-col gap-4">
      <div className="flex items-center justify-between gap-4">
        <Bar className="h-7 w-56" />
        <Bar className="hidden h-4 w-48 sm:block" />
      </div>
      <div className="flex flex-wrap items-center gap-2 rounded-lg border border-dashed border-border bg-card/70 px-4 py-3.5 sm:px-5">
        <Bar className="h-4 w-36" />
        <Bar className="h-6 w-40" />
        <Bar className="h-6 w-28" />
        <Bar className="h-6 w-20" />
      </div>
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="rounded-lg border border-border/80 bg-card shadow-soft">
          <div className="grid grid-cols-1 gap-4 p-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:gap-8 sm:p-6 sm:pb-5">
            <div className="flex gap-4">
              <div className="size-12 shrink-0 rounded-[14px] bg-muted-foreground/15" />
              <div className="flex flex-1 flex-col gap-2 pt-0.5">
                <Bar className="h-5 w-48 max-w-full" />
                <Bar className="h-4 w-64 max-w-full" />
                <Bar className="mt-1 h-4 w-80 max-w-full" />
              </div>
            </div>
            <div className="flex items-center gap-4 sm:w-44 sm:flex-col sm:items-end">
              <Bar className="h-10 w-20 rounded-md" />
              <Bar className="h-2 w-full" />
            </div>
          </div>
          <div className="flex flex-col gap-2.5 px-4 pb-5 sm:px-6">
            <Bar className="h-3.5 w-28" />
            <Bar className="h-4 w-full" />
            <Bar className="h-4 w-11/12" />
            <Bar className="h-4 w-3/4" />
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {TAG_WIDTHS.map((w) => (
                <div key={w} className={cn("h-6 rounded-full bg-muted-foreground/15", w)} />
              ))}
            </div>
          </div>
          <div className="flex gap-2 border-t border-border/70 px-4 py-3 sm:px-6">
            <div className="h-9 w-28 rounded-md bg-muted-foreground/15" />
            <div className="h-9 w-32 rounded-md bg-muted-foreground/15" />
          </div>
        </div>
      ))}
    </div>
  )
}
