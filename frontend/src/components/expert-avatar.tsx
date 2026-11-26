import { cn } from "cn"

const SIZES = {
  md: "size-12 rounded-[14px] text-base",
  lg: "size-20 rounded-[20px] text-2xl",
} as const

/**
 * Аватар с инициалами на цвете эксперта (avatar_color из данных — тёмные оттенки, белый текст ≥ 4.5:1).
 * Форма — скруглённый квадрат, как у логотипа «AE». Декоративный: имя всегда написано рядом.
 */
export function ExpertAvatar({
  initials,
  color,
  size = "md",
  className,
}: {
  initials: string
  color: string
  size?: keyof typeof SIZES
  className?: string
}) {
  return (
    <span
      aria-hidden
      className={cn("grid shrink-0 place-items-center font-heading font-bold text-white select-none", SIZES[size], className)}
      style={{ backgroundColor: color }}
    >
      {initials}
    </span>
  )
}
