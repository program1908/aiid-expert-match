import { domMax } from "framer-motion"

/**
 * Функции анимации framer-motion грузятся отдельным чанком (LazyMotion в providers.tsx): в первом бандле главной
 * остаётся только лёгкий `m`. domMax — с layout-анимациями (перестройка выдачи после 👎, layout="position").
 */
export default domMax
