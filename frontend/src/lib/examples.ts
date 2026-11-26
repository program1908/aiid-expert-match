import { Factory, Fuel, Globe, ShieldCheck, SpellCheck, Truck, type LucideIcon } from "lucide-react"

/**
 * Примеры запросов на главной. Текст запроса — демонстрационные данные на своём языке
 * (казахский пример остаётся казахским при любом языке интерфейса); подпись кнопки — из словаря.
 */
export const EXAMPLES: { id: "siem" | "couriers" | "defects" | "kazakh" | "english" | "typos"; icon: LucideIcon; query: string }[] = [
  {
    id: "siem",
    icon: ShieldCheck,
    query: "Нужен эксперт по кибербезопасности банков, желательно с опытом внедрения SIEM",
  },
  {
    id: "couriers",
    icon: Truck,
    query:
      "Курьеры ездят как попало, бензина уходит море, заказы опаздывают. Нужен тот, кто выстроит маршруты по-умному",
  },
  {
    id: "defects",
    icon: Factory,
    query: "Нужен человек, который научит нейросеть находить брак на конвейере по снимкам с камер",
  },
  {
    id: "kazakh",
    icon: Fuel,
    query: "Мұнай кен орындарын игеру және бұрғылау бойынша тәжірибелі сарапшы керек",
  },
  {
    id: "english",
    icon: Globe,
    query: "Looking for a product manager with fintech experience to launch a mobile banking app",
  },
  {
    id: "typos",
    icon: SpellCheck,
    query: "специалст по машиному обучению для прогнозированя спроса в ритейле",
  },
]
