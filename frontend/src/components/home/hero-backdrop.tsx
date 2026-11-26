/**
 * Декоративный фон hero: сетка с затуханием и два мягких свечения. Цвета — токены темы.
 * Мягкость даёт сам radial-gradient до прозрачного; filter: blur не нужен — он дорого растрируется без GPU
 * и задерживал первый кадр (LCP на телефоне в Lighthouse).
 */
export function HeroBackdrop() {
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0 -z-10 overflow-hidden">
      <div className="bg-grid absolute inset-0 [mask-image:radial-gradient(ellipse_70%_60%_at_50%_0%,black_40%,transparent_100%)]" />
      <div
        className="absolute top-[-18%] left-1/2 h-[560px] w-[min(1000px,140vw)] -translate-x-1/2 rounded-full"
        style={{ background: "radial-gradient(closest-side, var(--glow-1), transparent)" }}
      />
      <div
        className="absolute top-[18%] right-[4%] h-[320px] w-[min(460px,80vw)] rounded-full"
        style={{ background: "radial-gradient(closest-side, var(--glow-2), transparent)" }}
      />
    </div>
  )
}
