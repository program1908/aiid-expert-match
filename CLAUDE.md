# AIID Expert Match — хакатон AI in Engineering 2026 (METU, Алматы)

## Задача
Пользователь пишет запрос обычным языком (RU/KZ/EN), система за ≤30 с выдаёт ТОП-3+ экспертов
с **обоснованием** по фактам профиля и процентом совпадения. База 100+ экспертов из CSV.

- MUST: свободный текстовый запрос; топ-3+ с обоснованием; загрузка базы из CSV; путь «запрос → результат» без настройки.
- SHOULD: занятых ранжировать ниже; фильтр по отрасли; % совпадения.
- COULD: казахский язык; дашборд топ-5 компетенций; кнопки «подходит / не подходит».
- Оценка: точность на эталонах 30%, обоснование 15%, живой запрос жюри 15%, скорость 10%, занятость 10%, UI 10%, бонусы 10%.

## Жёсткие ограничения
- **Без платных API, полностью офлайн.** Модель эмбеддингов скачивается один раз в `models/`, дальше `local_files_only`.
- Только open-source. В UI — пометка «данные синтетические».
- Windows, Python 3.14 через `py`, окружение `.venv` (`.venv\Scripts\python.exe`).
- CSV читаем/пишем в UTF-8. Исходные CSV организаторов (если появятся) не изменять.

## Стек
pandas, numpy, scikit-learn, rank-bm25, **model2vec**, streamlit, plotly.

**Решение (ШАГ 1): без torch и sentence-transformers.** torch не скачался (медленная/обрывающаяся
сеть, колесо 127 МБ), поэтому семантика — статические эмбеддинги model2vec
(`minishlab/potion-multilingual-128M`, без torch). Где PROMPTS.md говорит «sentence-transformers»,
читать «model2vec». Запасной вариант, если model2vec недоступен: TF-IDF по символьным n-граммам
(`char_wb`) + словарь синонимов `src/synonyms.py`. Движок должен работать и без модели.

## Структура
```
src/            движок: generate.py (синтетика), loader.py (CSV → единая схема),
                search.py (гибрид BM25 + эмбеддинги), synonyms.py, explain.py
backend/        FastAPI поверх движка (портфолио 2.0): main.py, schemas.py, assistant.py (AI-ассистент)
frontend/       Next.js 16 (App Router) + TS + Tailwind 4 + shadcn/ui (radix-nova) — портфолио 2.0
legacy/         Streamlit-версия хакатона: app.py, ui.py, .streamlit/config.toml, check_app.py, Dockerfile
data/           experts.csv, reference_queries.csv, SCHEMA.md (схема колонок)
models/         локальная модель и кеш эмбеддингов (не в git)
results/        metrics*.json, stress_test.md; feedback.csv и screenshots/ — не в git
tests/          test_api.py, test_assistant.py, test_lang.py (pytest); stress_test.py, check_numbers.py,
                screenshots.py (legacy), screenshots_web.py (фронтенд → results/screenshots/v2/), e2e_web.py — скрипты
.github/        workflows/ci.yml — CI: pytest без модели, check_numbers, lint, typecheck, build
DEMO_SCRIPT.md  сценарий видео-демо на 2 минуты
docs/           screenshots/ — отобранные сжатые снимки для README (WebP), legacy/ — для PITCH.md
run.bat, docker-compose.yml (+ backend/Dockerfile, frontend/Dockerfile) — запуск одной командой
evaluate.py     метрики «до/после» на эталонных запросах
deploy/         hf-space/ — README.md (метаданные HF) и Dockerfile для Hugging Face Spaces; инструкция — docs/DEPLOY.md
docs/process/   PROMPTS.md — план хакатона (ШАГ 1–7), PROMPTS2.md — портфолио 2.0 (ШАГ 1–9): задачи для Claude Code
```

## Портфолио 2.0 (PROMPTS2.md): правила
- Изменения поиска — только с разбором, проверкой на reference+dev и одним прогоном control (решение
  пользователя; заменило прежнее «логику поиска не менять»). Перед правкой — снимок `results/metrics_v<N>.json`.
  После правок только данных — `evaluate.py --sets reference,dev --out <вне results>` и сверка с metrics.json
  (кроме avg_ms).
- Контакты только заведомо ненастоящие: `@example.com`, `+7 700 000 xx xx`, Telegram `@demo_…`.
  **LinkedIn убран полностью (решение пользователя)** — не добавлять ни в данные, ни в API, ни в UI,
  хотя PROMPTS2.md ШАГ 4 его упоминает: в блоке «Связаться» только Email, Telegram, Телефон и «Скопировать».
  Генерируются отдельным rng (`add_contacts`) после присвоения id. Секреты — только в .env (в .gitignore).

## API (backend/, ПОРТФОЛИО ШАГ 1)
- Модель и индекс демо-базы грузятся один раз в lifespan (~7 с); поиск под `threading.Lock` базы.
- Эндпоинты: health, search, experts (список/фильтры/сортировка), experts/{id} (+3 похожих; `?query=` →
  обоснование для этого эксперта тем же поиском с exclude остальных), stats, metrics (`?compact=`), metrics/history (ШАГ 7), feedback,
  upload-csv. Своя база → `base: "csv-<sha1>"` (до 3 в памяти, эмбеддинги без файлового кеша), параметр `base`
  у search/experts/stats/feedback. Статусы поиска: ok / no_strong_match (<30 %) / no_results / no_words.
- `understood.requirements[].concepts` — во что разобрано требование («кен орындарын игеру» → «разработка
  месторождений»), из `Unit.groups` через `syn.title`; только представление, ранжирование не трогает (ШАГ 3).
- `python -m pytest` — только tests/test_*.py (pytest.ini), иначе соберётся stress_test.py и перезапишет
  results/stress_test.md. Streamlit-проверка — `python legacy\check_app.py` (не test_*, чтобы pytest её не трогал).

## Фронтенд (frontend/, ПОРТФОЛИО ШАГ 2)
- **Next.js 16.4 — не та версия, что в памяти модели.** Перед кодом читать `frontend/node_modules/next/dist/docs/`
  (так требует frontend/AGENTS.md). Включены `cacheComponents` + `partialPrefetching`: cookies()/headers()/
  searchParams в layout делают всё блокирующим, `useSearchParams` — только внутри `<Suspense>`.
- i18n: язык — первый сегмент URL (`/ru`, `/kz`, `/en`), корневой layout `src/app/[lang]/layout.tsx` с
  generateStaticParams → все страницы статические. `src/proxy.ts` (бывший middleware) ведёт «/…» на язык из cookie
  `aiid-locale` → Accept-Language → ru. Сервер: `getI18n()` (next/root-params); клиент: `useI18n()`.
  Словари `frontend/messages/{ru,kz,en}.json`; структура задаётся ru.json, недостающий ключ в kz/en — ошибка TS
  при сборке. Отрасли из данных (по-русски) переводятся через `messages.industries`. `<html lang>` для KZ — `kk`.
  Казахские тексты написаны без носителя — перед публикацией показать носителю.
- Дизайн-токены — `src/app/globals.css` (индиго #4F46E5, `--radius` 16px для карточек, 12px для кнопок/полей,
  тени `shadow-soft`/`shadow-lift`, цвета статусов success/warning/danger). Шрифты Manrope (font-heading) + Inter
  через next/font (subsets cyrillic-ext — казахские буквы). Тема — next-themes (class), по умолчанию системная.
- shadcn 4 ставит пакет `cn` (официальный, shadcn-ui/cn) вместо clsx + tailwind-merge — это нормально.
- Состояние поиска — в адресе: `?q=…&industry=…&k=5&avail=0` (`src/lib/search-state.ts`). Панель подтягивает
  поля из адреса при его смене («Назад», «Искать во всех отраслях») правкой состояния во время рендера, без remount.
- Несуществующие адреса: `[lang]/[...rest]` → notFound() → локализованная `[lang]/not-found.tsx` (HTTP 404).
- Шапка: `usePathname` только внутри `<Suspense>` (NavLinks), LocaleSwitcher читает `window.location` в обработчике —
  иначе страницы с динамическим сегментом (`/experts/[id]`) падают при сборке (cacheComponents).
- Проверки: `npm run build`, `npm run lint` (в frontend/); скриншоты при поднятых :8000 и :3000 —
  `python tests\screenshots_web.py http://localhost:3000 [--locales=ru,kz,en] [--only=home|search|catalog|expert|shortlist|assistant|base|dashboard|metrics|about]`
  (главная + выдача SIEM/казахский/курьеры, 1440/390, обе темы; ошибки консоли, перелив, 2–3 пункта обоснования).

## Выдача (frontend/src/components/search/, ПОРТФОЛИО ШАГ 3)
- Выдача на главной под панелью (`SearchResultsFromUrl` в `<Suspense>`), данные — из браузера в FastAPI.
  Режим выдачи без JS: `<section data-results>` + вариант `results:` в globals.css (`:has()`) сжимает hero
  и прячет «Что умеет поиск». У блоков hero `transition-none`: `duration-700` иначе анимирует отступы, и прокрутка
  к выдаче промахивается. Прокрутка — только при смене запроса действием пользователя, не при открытии ссылки.
- Хранилища на `useSyncExternalStore`, без библиотек: `lib/search-store.ts` (кеш ответов в памяти, LRU 40; пока
  ищется замена скрытому, показывается прошлая выдача без него), `lib/session-votes.ts` (👍/👎 по запросу — только
  в памяти, до перезагрузки, как в legacy; 👎 → поиск с `exclude`, подставляется следующий), `lib/shortlist.ts`
  (localStorage `aiid-shortlist:v1`, снимок карточки с запросом и обоснованием — для ШАГА 5).
- Обоснования — на языке запроса (`lang` на списке). Подсветка: цитата «…»/“…” = совпавший навык → `<mark>`,
  = слово запроса → жирным. Крупный процент — ИТОГОВЫЙ (решение пользователя): 100 × score = совпадение × множитель
  занятости, поэтому сверху вниз проценты не растут (`finalPercent`); при множителе < 1 исходный процент и множитель —
  в подсказке на шкале («с учётом занятости»). В шорт-лист пишется итоговый, в /api/feedback — исходный match_percent.
- Отзывы при ручной проверке пишутся в настоящий results/feedback.csv — тестовые строки потом удалять.

## Профиль и каталог (frontend/src/components/expert, catalog; ПОРТФОЛИО ШАГ 4)
- «Подробнее» — настоящая ссылка на `/[lang]/experts/[id]?q=…[&avail=0]`; обычный клик открывает Sheet поверх выдачи
  (`lib/expert-sheet.ts`: `?expert=` через history.pushState, «Назад»/Esc/крестик закрывают, похожий эксперт в панели —
  replaceState). Профиль один на страницу и панель: `ExpertProfile` + загрузчик `ExpertProfileView` (скелетон, 404, офлайн).
- Данные — из браузера (`lib/resource.ts`: кеш на useSyncExternalStore, ключ — аргументы загрузчика). Страница профиля —
  статическая оболочка + `<Suspense>` (useParams/useSearchParams); `<title>` с именем ставит React 19.
- API: `match` в /api/experts/{id}?query= отдаёт ещё `score` и `availability_factor` — профиль показывает тот же итоговый
  процент, что карточка. «Связаться»: Email, Telegram, Телефон, «Скопировать контакты» (буфер обмена) и плашка
  «Контакты вымышленные — демо-данные». LinkedIn НЕ добавлять (решение пользователя).
- Каталог `/experts`: состояние в адресе (`lib/catalog-state.ts`: q, industry, avail, sort, page), поиск с задержкой
  300 мс (replaceState), фильтры и страницы — pushState; пока грузится новая страница, старая видна приглушённой.
- Языки эксперта из данных переводятся через `messages.languageNames` (как отрасли).
- «Связаться»: почта — две неразрывные части («имя» и «@домен»), перенос только перед «@», иначе многоточие;
  полное значение — в title. В плашке маска «+7 700 000 …» с неразрывными пробелами (в messages — U+00A0).

## AI-ассистент (backend/assistant.py, frontend/src/components/assistant; ПОРТФОЛИО ШАГ 6)
- Два режима: `claude` (официальный SDK `anthropic` 2.x, ручной цикл на Messages API — нужны лимит вызовов, дедлайн,
  карточки и автопереход) и `offline` (правила: отрасль → срочность → поиск). Без ключа, при ошибке API, таймауте,
  отказе (refusal) или пустом ответе — офлайн с `notice`; кнопка офлайн-сценария (`option`) всегда офлайн.
- Ключ ANTHROPIC_API_KEY и ANTHROPIC_MODEL (по умолчанию claude-sonnet-5-5) — только на бэкенде, из окружения или
  `.env` в корне (`load_env_file`, не перезаписывает заданные переменные; `.env.example` в репозитории). Ключ не
  логируется (`repr=False`), не уходит во фронтенд; /api/assistant/status говорит только режим.
- Запрос к Claude: `beta.messages.create`, `output_config.effort` (ASSISTANT_EFFORT, по умолчанию low), без `thinking`
  (адаптивный по умолчанию), `tool_choice` только auto/none (forced = 400 на Sonnet 5.5), инструменты `strict` (nullable
  через anyOf+null, без minimum/maximum), `fallbacks: "default"` + beta `server-side-fallback-2026-07-01`.
  Лимиты: max_tokens (ASSISTANT_MAX_TOKENS), ≤ 5 вызовов (после — запрос с tool_choice none, лишние вызовы — is_error),
  общий таймаут ASSISTANT_TIMEOUT (max_retries=0, timeout = остаток). В цикле ответ модели возвращается целиком.
- История между репликами — только текст (блоки мышления прошлых ответов не пересылаются — убирать все разрешено).
- Называть можно только экспертов из результатов инструментов (search_experts, get_expert и его similar): карточки —
  только для упомянутых id из `seen`; id базы вне результатов → notice `unverified`. Ссылки — `profile_url` из инструмента.
- Тесты: tests/test_assistant.py, реальный API не вызывается — conftest.py обнуляет ключ и подменяет `_make_client`;
  Claude-режим — фейковый клиент и настоящий SDK поверх `httpx2.MockTransport` (SDK 2.x шлёт ключ в `authorization`).
  Клиент TestClient и движок — общие на сессию (conftest.py).
- Фронтенд: плавающая кнопка в layout, панель — Sheet; лента чата — отдельный чанк (next/dynamic). Чат хранится в
  памяти вкладки (`lib/assistant-store.ts`), в шапке — метка «Claude» / «Офлайн-режим». Ответ рендерит мини-Markdown
  (`chat-text.tsx`): только внутренние ссылки, внешние — текстом, без HTML.

## Дашборд, метрики, «О проекте» (frontend/src/components/{dashboard,metrics,about}, ПОРТФОЛИО ШАГ 7)
- Цвета графиков — токены `--viz-*` в globals.css, каждый набор проверен валидатором скилла dataviz в обеих темах
  (значения ΔE — в комментарии к токенам). Занятость: emerald/amber/rose, но шаги под заливку, а не текстовые
  `--success/--warning/--danger` (их тройка не прошла: rose↔amber ΔE 11,5 < 15). «До → после» — один тон индиго в два
  шага (ordinal). Сигналы поиска на /about — `--viz-sig-1..3` (старые `--chart-1..3` не прошли: teal↔green). Текст
  внутри заливок — по WCAG AA (axe, ШАГ 8): белый, но на янтарном и бирюзовом — тёмный #0f1222. Новые графики — только через валидатор, цвета не подбирать на глаз.
- recharts 3.10.1 (точная версия) — только график «Занятость по отраслям»; полосы топ-5 и гантели — HTML. В recharts 3
  подписи делений рендерятся в отдельном слое svg (не внутри `.recharts-yAxis`), фокус получает сам `svg.recharts-surface`,
  клавиатура — только ←/→ и в вертикальной раскладке наоборот: ↓/↑ переводятся в них (`onKeyDownCapture`). Подписи оси Y
  переносятся по ширине из canvas `measureText`, предел — от фактического `x` деления (он меньше ширины оси).
- Дашборд: загрузка CSV — кнопка или перетаскивание на плашку источника; база становится выбранной для всего
  приложения (см. «Своя база» ниже).
- /metrics: `GET /api/metrics/history` — гибрид из results/metrics_before.json → metrics_v1.json → metrics.json
  с честными датами (`control_at` = generated_at, `reference_dev_at`; у v1 контрольные 20.11 13:31 раньше эталонов/dev
  23:47). Пометка про control (дословно, решение пользователя) — над всеми цифрами. Блок «Честно о цифрах» считает
  рост/снижение control v1 → сейчас из данных, а не текстом. Цель 15/20 — константа CONTROL_GOAL.
- /about — серверная страница; пример запроса SIEM — реальный ответ API (разбор и первый пункт обоснования) в константе
  EXAMPLE; при смене данных/движка сверить. Лицензии сверены с метаданными пакетов (pip/npm).
- `request()` в lib/api.ts ставит JSON Content-Type только для строкового тела (FormData — свой multipart).
- Скриншоты: `--only=dashboard|metrics|about` (проверяют плитки, обрезку подписей оси, 3 карточки «до → после», пометку 25.11).

## Своя база во всём приложении (lib/active-base.ts, components/base-bar.tsx; доработка перед ШАГОМ 8)
- Выбранная база — localStorage `aiid-base:v1` ({id, name, experts}), общая для вкладок (профиль в новой вкладке —
  в той же базе: id экспертов разных баз совпадают). `useActiveBase()` — undefined до гидратации: загрузчики в это время
  ничего не запрашивают (иначе мигнут демо-данные). Без `?base=` в адресе.
- Все данные — с базой: `createBaseResource` (lib/resource.ts) кладёт базу первым аргументом ключа и запроса (профиль,
  каталог, шорт-лист, статистика); search-store — база в ключе кеша; 👍/👎 в памяти — ключ «база|запрос»; отзыв и
  ассистент получают `base`. Смена базы сбрасывает чат ассистента, поздний ответ отбрасывается (generation).
- Шорт-лист — свой список у каждой базы: демо — прежний ключ `aiid-shortlist:v1`, своя — `aiid-shortlist:v1:<id>`;
  id своей базы — sha1 файла, поэтому повторная загрузка того же CSV возвращает и его шорт-лист.
- Пропала база (сервер перезапускали): бэкенд отвечает 404 с `detail.code = "base_not_found"` (у «эксперта нет» —
  строка), `request()` в api.ts сообщает об этом `markBaseLost` → назад к демо и плашка «Загруженной базы … больше нет».
  Плюс одна сверка с /api/health при загрузке страницы (`verifyActiveBase`) — даже где запросов с base нет.
- Плашка под шапкой: «Своя база: N экспертов» (склонение — `base.experts`), имя файла (с 640 px), «Вернуться к демо».
  Со своей базой бейдж «Данные синтетические» и пометка в чате скрыты. /metrics всегда по демо-базе — пометка на странице.
- Плавающая кнопка ассистента: на телефоне круглая (только иконка), с 640 px — с текстом. Нижний отступ подвала
  (pb-24 / sm:pb-28) — место под неё: в конце прокрутки она ничего не закрывает. screenshots_web.py проверяет это на
  каждой странице (FAB_OVERLAP_JS; учитывает checkVisibility — закрытый <details> Chromium тоже отдаёт с координатами).
- Тесты: test_api.py — своя база (поиск, фильтр, занятость, каталог, профиль с тем же id, похожие, статистика, отзыв),
  офлайн-ассистент по ней, base_not_found на всех эндпоинтах. Скриншоты `--only=base` загружают CSV из 110 экспертов.

## Шорт-лист и сравнение (frontend/src/components/shortlist, ПОРТФОЛИО ШАГ 5)
- Хранилище `lib/shortlist.ts` (localStorage `aiid-shortlist:v1`): снимок карточки — запрос, итоговый %, причины.
  Кнопка `ShortlistToggle` — в карточке выдачи и в шапке профиля; счётчик — в шапке сайта и на кнопке мобильного меню.
- `lib/last-search.ts` (`aiid-last-search:v1`) запоминает последний выполненный поиск; «совпадение с последним
  запросом» в шорт-листе и сравнении — /api/experts/{id}?query=<последний запрос> для всех сразу (`shortlistResource`).
- /shortlist: до гидратации — скелетон (список только в браузере). Сравнение 2–3 (по умолчанию первые три), лучшие
  значения выделены; на телефоне таблица прокручивается в своём контейнере (`relative` обязателен: иначе абсолютные
  .sr-only внутри таблицы растягивают страницу).
- Экспорт (`lib/shortlist-export.ts`): «Скопировать для заказчика» — текст с именами, причинами (по запросу, с которого
  добавлен эксперт) и контактами + пометка «синтетические»; CSV — UTF-8 с BOM, «;», колонки как в data/SCHEMA.md
  + query, match_percent, reasons, added_at; загрузчик базы его принимает. Имя файла — по локальной дате.

## Полировка и запуск (ПОРТФОЛИО ШАГ 8)
- Проверки: адаптив 390/768/1440 (`screenshots_web.py --sizes=768x1024`), axe-core 4.14 (WCAG 2.2 AA, 10 страниц × 3 ширины ×
  2 темы — 0 нарушений), Lighthouse 13.5 на главной: десктоп 100/100/100/100, телефон 89/100/100/100 (симуляция).
  Почему телефон не 90+: в headless Chrome первый кадр ≈ 300 мс даже без JS; всё, что успело загрузиться до него (JS ядра
  React/Next ≈ 130 КБ, Radix ≈ 70 КБ, шрифты 134 КБ), lantern включает в граф LCP. Дальше — только менять компоненты
  первого экрана (нативный select вместо Radix и т. п.) — решение пользователя.
- Что дало прирост (85 → 89): текст hero без анимации появления (проявление из прозрачности засчитывалось в LCP по концу);
  framer-motion только внутри `MotionScope` (LazyMotion + domMax отдельным чанком; провайдер в layout его не грузит);
  выдача — отдельным чанком (`search-results-from-url.tsx`, next/dynamic, предзагрузка через 2,5 с в простое; прокрутка
  к выдаче ждёт появления секции); подпись «В базе N экспертов» — запрос в простое; `preconnect` к API в layout;
  кнопки-примеры на CSS. Не помогло и откатано: Manrope без предзагрузки, cyrillic-ext без предзагрузки (на главной есть
  «Қазақша» — FCP хуже).
- Доступность: ссылка-логотип без aria-label (имя = видимый текст + sr-only «— на главную»); число шорт-листа — часть
  имени ссылки меню («Шорт-лист 2»), у кнопки мобильного меню — в aria-label; полоса бейджей — `<aside aria-label>`;
  прокручиваемые таблицы — `tabIndex=0 role=region` с уникальной подписью; на мобильной ширине у сеток явная колонка
  `grid-cols-1` (неявная `auto` растягивалась по неразрывному содержимому — профиль E011 переливался на 37 px).
- SEO: `metadataBase` из NEXT_PUBLIC_SITE_URL (по умолчанию http://localhost:3000) — абсолютные hreflang.
- run.bat: `run.bat` (API :8000 + `npm run start` :3000 в отдельных окнах, ожидание /api/health и /ru, браузер),
  `dev`, `rebuild` (пересборка после правок; иначе берётся готовый .next), `legacy` (Streamlit :8501). Нужен Node 20+.
  `cmd /c run.bat` из чужой папки может не найти файл (AutoRun cmd) — запускать по полному пути или двойным щелчком.
- Docker: docker-compose.yml — api (backend/Dockerfile, контекст — корень, .dockerignore без frontend/) и web
  (frontend/Dockerfile, NEXT_PUBLIC_API_URL — адрес API для браузера, задаётся при сборке). Ключ Claude — `env_file: .env`
  (required: false), в образ не копируется.
- README: скриншоты — docs/screenshots/*.webp (8 шт., ≈ 0,4 МБ), схема — mermaid. Вкладка «О проекте» legacy показывает README
  через `readme_for_streamlit` (без картинок, галереи и mermaid). check_numbers: 0 расхождений.
- Git: .gitignore — ещё node_modules/, .next/, results/screenshots/, .playwright-mcp/, AIID_slides.pdf (материалы
  организаторов). Первый коммит — локально; push и репозиторий на GitHub — только вместе с пользователем.

## Финальная проверка портфолио (ПОРТФОЛИО ШАГ 9)
- Прогон с нуля — на чистом клоне репозитория (модель подключается ссылкой: в git её нет): pytest 70 passed;
  `evaluate.py --sets reference,dev --out <вне results>` — 139 значений совпали с metrics.json (control не пересчитывался);
  `npm ci` + lint + typecheck + build — без ошибок.
- `npm run typecheck` = `next typegen && tsc --noEmit`: на чистом клоне `tsc` без typegen не знает `LayoutProps`.
- tests/e2e_web.py — сквозной сценарий пользователя (поиск с Enter → «Подробнее»/Esc → профиль → шорт-лист из профиля
  и выдачи → сравнение → CSV → ассистент → «Подробнее» из чата → дашборд), `--width`, `--theme`; 12/12 на 1440/768/390.
  Next 16 (cacheComponents) держит прошлые страницы в DOM скрытыми (React Activity) — в тестах `main h1:visible`,
  а не `main h1`. На телефоне ссылки шапки — в мобильном меню.
- CI без модели (AIID_NO_MODEL=1): тест эталонов сверяет число попаданий с вариантом из metrics.json для режима
  (с моделью — hybrid 7/7, без — hybrid_no_model 6/7). Локально без модели: 69 passed, 1 skipped.
- Превью ссылки: `app/[lang]/opengraph-image.jpg` и `twitter-image.jpg` (1200×630, кадр выдачи) + `.alt.txt`;
  абсолютный адрес даёт metadataBase. README: анимация docs/screenshots/demo.webp (6 кадров, ≈ 250 КБ), English summary.
- Git: user.email только для этого репозитория — noreply GitHub (решение пользователя); первый коммит переподписан
  (`--amend --reset-author`, туда же вошли docs/process/ и раздел «Как делался проект»). Push — только вместе с пользователем.

## Публикация (deploy/, docs/DEPLOY.md; после ШАГА 9)
- Сам проект не деплоится — только готовые файлы и инструкция для пользователя.
- API → Hugging Face Spaces (Docker): `deploy/hf-space/Dockerfile` при сборке клонирует публичный GitHub-репозиторий
  (`ADD …/commits/main` сбрасывает кеш слоя клонирования при новом коммите), ставит requirements.txt, скачивает модель,
  запускает uvicorn на 0.0.0.0:7860 от пользователя UID 1000 (так требуют Spaces; ему нужна запись в models/ и results/).
  `README.md` Space — метаданные `sdk: docker`, `app_port: 7860`. Docker на машине нет — образ не собирался; запуск
  «как в Space» (порт 7860, ALLOWED_ORIGINS) проверен локально.
- CORS: `cors_settings()` в backend/main.py — ALLOWED_ORIGINS → прежнее AIID_CORS_ORIGINS → localhost:3000 и
  127.0.0.1:3000 по умолчанию; слеш в конце отбрасывается; ALLOWED_ORIGIN_REGEX — для превью-адресов Vercel.
  Заданный ALLOWED_ORIGINS заменяет localhost (его нужно дописать явно).
- Сайт → Vercel (Root Directory `frontend`): NEXT_PUBLIC_API_URL — адрес Space; metadataBase: NEXT_PUBLIC_SITE_URL →
  `https://${VERCEL_PROJECT_PRODUCTION_URL}` → localhost:3000. Сборка в API не ходит: проверено с
  NEXT_PUBLIC_API_URL=https://aiid-api.invalid при выключенном бэкенде. NEXT_PUBLIC_* встраиваются при сборке —
  после смены нужен Redeploy.

## Поиск (src/search.py, ШАГ 2)
- Сигналы, все в 0..1 и абсолютные: `bm25` — idf-взвешенное покрытие требований запроса
  (понятие словаря или слово; присутствие слова в профиле — по формуле BM25); `char` — TF-IDF
  по символьным n-граммам; `semantic` — косинус model2vec (профиль и лучший фрагмент).
  char и semantic калибруются на самой базе (отрыв от медианы). Процент = 100 × релевантность,
  итоговый скор = релевантность × множитель занятости. Веса и множители — в `src/config.py`.
- Словарь `src/synonyms.py` — общий словарь предметных областей, НЕ подгонка под эталоны.
  `related` связывает только навыки с навыками; связи «отрасль ↔ навык» не добавлять
  (иначе требование «ритейл» засчитывается за навык «прогнозирование спроса»).
- Без файлов модели движок молча работает на bm25 + char (`weights_no_model`).
- B3 (решение пользователя, 2026-11-25, после разбора Q5): для KZ/EN запросов (`detect_lang`, теперь в
  `src/textproc.py`, реэкспорт из explain) char не учитывается — `effective_weights`: 0.1/0.45/0.45 → 0.18/0/0.82.
  Причина: профили на русском, n-граммы казахского запроса совпадали только случайно («тау-кен» ↔ «кен орындары»).
  Без модели правило не действует. Русский текст с английскими терминами — `ru` (tests/test_lang.py).
  `tune_weights.py` считает с тем же правилом.
- Сеть здесь медленная и рвётся: модель качать только через `src.download_model`
  (HTTP Range с докачкой и проверкой sha256); snapshot_download/hf_xet докачивать не умеют.

## Оценка (evaluate.py, ШАГ 3 + исправления)
- Три набора, не смешивать: `data/reference_queries.csv` (7 эталонов), `data/dev_queries.csv`
  (20 перефразировок для ПОДСТРОЙКИ, sha256 20ca53a5…, `src/make_dev_queries.py`) и
  `data/paraphrase_queries.csv` (20 КОНТРОЛЬНЫХ, sha256 93a267f0…, `src/make_paraphrases.py`).
- **Контрольные — только замер.** Под них ничего не подгонять (ни словарь, ни веса, ни стеммер).
  Параметры подбираются `src/tune_weights.py` только на dev.
- Генератор: должность выбирается по навыкам отдельным RNG, основной RNG не меняется → id, навыки
  и вся разметка стабильны при правках должностей.
- ФИНАЛ (решение пользователя): веса bm25 0.1 / char 0.45 / semantic 0.45, без модели — char 1.0.
  Контрольные не использовать для правок; прогон control — один раз на каждое изменение поиска, по правилу выше.
- Сейчас (B3, 2026-11-25): эталоны 7/7 (P@3 0.905, nDCG 0.866), dev 10/20 (MRR 0.525, nDCG 0.370),
  контрольные 14/20 (MRR 0.660, nDCG 0.586, R@5 0.637 — ниже прежних 0.649; цель 15/20 не достигнута).
  Прежний контрольный замер (2026-11-20) был до правок ШАГА 7 — изменения русских control-запросов от них, не от B3.
  Снимки: results/metrics_before.json, metrics_data_fix.json, metrics_v1.json (до B3).
  Решение пользователя: B3 оставлен. README, PITCH и вкладка «Метрики» legacy обновлены (check_numbers: 0);
  формулировка про control везде: «первый замер 20.11, один повторный прогон 25.11 после правки B3, без подстройки».

## Обоснования (src/explain.py, ШАГ 4)
- `explain_results(engine, results, info)` → 2–3 пункта на языке запроса (ru/kz/en, `detect_lang`):
  навыки (буквально / «вы искали X → у эксперта Y» / смежное, «закрыто N из M»), ближайший к запросу
  проект или фраза bio, отрасль (как контекст) + стаж + занятость («через N нед.» только при дате).
- Источник фактов — `ExpertSearch.requirement_evidence()` (поиск по фрагментам профиля); на нём же
  теги `matched_skills`. Слово внутри чужой словарной фразы не засчитывается. Ранжирование не меняет.
- Все цитаты в «…» дословно из профиля или запроса (проверено на эталонах + dev, 0 нарушений).
  Метки требований — дословные фрагменты запроса (`_label`).

## Приложение (legacy/app.py, ШАГ 5; перенесено в legacy/ на ПОРТФОЛИО ШАГЕ 1)
- Запуск из корня: `python -m streamlit run legacy/app.py`; app.py сам добавляет корень в sys.path,
  config.toml лежит в legacy/.streamlit/ (Streamlit читает config рядом со скриптом).
- Модель грузится один раз на процесс (`get_model`, st.cache_resource), индекс базы — `get_engine(base_key)`;
  экран загрузки с этапами только при холодном старте. Своя база из CSV — эмбеддинги без файлового кеша.
- Оформление и графики — `legacy/ui.py` (CSS, карточки, plotly; цвета «до/после» проверены валидатором
  dataviz), отметки 👍/👎 — `src/feedback.py` → results/feedback.csv (AIID_FEEDBACK для тестов).
  Решение пользователя: 👎/👍 действуют ТОЛЬКО в текущей сессии (st.session_state `hidden`/`liked`),
  CSV — лишь журнал отзывов и на выдачу не влияет (репетиции не портят демо).
- Streamlit не перезагружает изменённые модули src/ на живом сервере — после правок перезапускать.
- `legacy/.streamlit/config.toml`: browser.serverAddress задан, иначе headless-Streamlit ходит в интернет за внешним IP.
- Проверки: `python legacy\check_app.py` (AppTest, 28 проверок), `python tests\stress_test.py` (15 «живых»
  запросов → results/stress_test.md), `python tests\check_numbers.py` (цифры README/PITCH против metrics.json),
  `python tests\screenshots.py <url>`
  (Playwright + системный Edge, requirements-dev.txt) → results/screenshots/.

## Сдача (ШАГ 6)
- README.md (1 страница, показывается во вкладке «О проекте»), PITCH.md (6 слайдов, 2 спикера, демо:
  SIEM → казахский → курьеры → 👎 → Метрики, 10 вопросов). Цифры в обоих — из results/metrics.json;
  при смене весов/данных пересверить (ШАГ 7, п.3).
- run.bat (переписан на ПОРТФОЛИО ШАГЕ 8, см. ниже): только ASCII, CRLF (Write пишет LF — после правок конвертировать
  и проверить байты); скачивает модель через `src.download_model`; `AIID_SKIP_START=1` — подготовка без запуска.
- Dockerfile Streamlit-версии — теперь legacy/Dockerfile (собирать из корня: `-f legacy/Dockerfile .`). Docker на машине
  разработки нет — образы не собирались.

## Финальная проверка (ШАГ 7)
- Прогон с нуля без контрольных: `evaluate.py --sets reference,dev --out <вне results>` и сверка с metrics.json
  (125 значений, 0 расхождений). Контрольные по договорённости не пересчитывались.
- Исправлены ошибки стеммера (окончания -ым/-им; «-ть» только при основе ≥ 4: «нефть»≠«неф») — метрики эталонов/dev
  не изменились; пометка в metrics.json["note"].
- Решение пользователя (применено): отрасль-контекст НЕ добавляется в текст запроса для эмбеддингов
  (`_semantic_text`). Эталоны nDCG 0,841→0,862, dev MRR 0,523→0,515; стресс-тест 15/15. Эталоны и dev
  в metrics.json обновлены (`reference_dev_updated_at`), раздел control был исходным замером (теперь он
  в metrics_v1.json; после B3 control перемерен — см. «Оценка»).

## Команды
```
.venv\Scripts\python.exe src\generate.py        # пересоздать синтетические данные (seed фиксирован)
.venv\Scripts\python.exe -m src.loader          # сводка по базе и эталонам
.venv\Scripts\python.exe -m src.download_model  # скачать модель в models/ (один раз)
.venv\Scripts\python.exe -m src.search "запрос" [-k 5] [--industry ...] [--no-model]
.venv\Scripts\python.exe -m src.explain "запрос" [-k 3] [--no-model]   # выдача с обоснованиями
.venv\Scripts\python.exe -m src.tune_weights    # подбор весов на эталонах
.venv\Scripts\python.exe evaluate.py            # метрики до/после → results/metrics.json
.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8000   # API, документация /docs
.venv\Scripts\python.exe -m pytest              # тесты API (tests/test_api.py)
cd frontend; npm run dev                         # фронтенд http://localhost:3000 (API — NEXT_PUBLIC_API_URL)
cd frontend; npm run build; npm run start        # продакшен-сборка
.venv\Scripts\python.exe -m streamlit run legacy/app.py --server.headless true   # старое приложение
```
