# AIID Expert Match — фронтенд

Next.js 16 (App Router) · TypeScript · Tailwind CSS 4 · shadcn/ui · lucide-react · framer-motion · next-themes.
Интерфейс на RU / KZ / EN, светлая и тёмная темы. Данные синтетические.

```bash
cp .env.example .env.local   # NEXT_PUBLIC_API_URL=http://localhost:8000 — адрес backend/main.py
npm install
npm run dev                  # http://localhost:3000 → перенаправит на /ru, /kz или /en
npm run build && npm run start
npm run lint
```

- Язык — первый сегмент адреса; словари в `messages/*.json` (структура задаётся `ru.json`).
- Дизайн-токены (цвета, радиусы, тени, шрифты) — `src/app/globals.css`.
- API-клиент — `src/lib/api.ts`; состояние поиска хранится в адресе (`src/lib/search-state.ts`).
