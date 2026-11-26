import { notFound } from "next/navigation"

/** Любой несуществующий адрес внутри /<язык>/… → локализованная страница 404 ([lang]/not-found.tsx) с шапкой и темой. */
export default function UnknownPage() {
  notFound()
}
