# Публикация: API — на Hugging Face Spaces, сайт — на Vercel

Что получится:

```
https://aiid-expert-match.vercel.app            сайт (Next.js, Vercel)
        │  браузер ходит в API напрямую
        ▼
https://<логин>-aiid-expert-match-api.hf.space   API (FastAPI в Docker, Hugging Face Spaces)
```

Оба сервиса бесплатны. Порядок важен: сначала API (нужен его адрес для сайта), потом сайт, потом «связать» их —
сообщить API адрес сайта. Займёт около 30 минут, из них 15 — ожидание первой сборки API.

Понадобится аккаунт на GitHub, где лежит репозиторий `program1908/aiid-expert-match`.

## Шаг 1. API на Hugging Face Spaces

1. Зайдите на https://huggingface.co → **Sign Up**, зарегистрируйтесь и подтвердите почту по письму.
2. Откройте https://huggingface.co/new-space (или: аватар справа вверху → **New Space**).
3. Заполните форму:
   - **Owner** — ваш логин;
   - **Space name** — `aiid-expert-match-api`;
   - **License** — `mit`;
   - **Select the Space SDK** — **Docker**, шаблон — **Blank**;
   - **Space hardware** — **CPU basic · 2 vCPU · 16 GB · FREE**;
   - **Public** — оставьте отмеченным.

   Нажмите **Create Space**.
4. Загрузите два файла из папки `deploy/hf-space/` репозитория — `README.md` и `Dockerfile`.
   Где их взять: на GitHub откройте файл → кнопка **Download raw file** (значок со стрелкой вниз над текстом файла).
   В Space: вкладка **Files** → **+ Add file** → **Upload files** → перетащите оба файла → **Commit changes to main**.
   `README.md` заменит тот, что Space создал сам, — так и нужно: в нём настройки (`sdk: docker`, `app_port: 7860`).
5. Сборка начнётся сама. Вверху страницы статус: **Building** → **Running**. Первый раз — 10–15 минут
   (Python-пакеты и модель эмбеддингов на 531 МБ). Ход сборки виден по кнопке **Logs**.
6. Проверьте, что API работает. Адрес Space выглядит так: `https://<логин>-aiid-expert-match-api.hf.space`
   (точки и подчёркивания в логине заменяются на `-`; точный адрес — меню **⋯** справа вверху → **Embed this Space** →
   **Direct URL**). Откройте:
   - `<адрес>/api/health` — должно быть `"status":"ok"` и `"experts":130`;
   - `<адрес>/docs` — документация API.
7. Необязательно — ассистент с Claude. **Settings** → **Variables and secrets** → **New secret**:
   Name `ANTHROPIC_API_KEY`, Value — ваш ключ → **Save**. Без ключа ассистент работает в офлайн-режиме на правилах —
   так и задумано. Ключ кладите только в **Secrets** (не в Variables): секреты не видны другим.

Адрес сайта для API (`ALLOWED_ORIGINS`) зададим на шаге 3 — его ещё нет.

## Шаг 2. Сайт на Vercel

1. Зайдите на https://vercel.com → **Sign Up** → **Continue with GitHub** — войдите тем же аккаунтом, где репозиторий.
2. **Add New…** → **Project**. В списке **Import Git Repository** найдите `aiid-expert-match` → **Import**.
   Если репозитория в списке нет: **Adjust GitHub App Permissions** → дайте Vercel доступ к нему.
3. На экране **Configure Project**:
   - **Project Name** — `aiid-expert-match`. Из имени получится адрес `https://aiid-expert-match.vercel.app`
     (если имя занято, Vercel добавит к нему окончание — тогда используйте тот адрес, который он покажет);
   - **Framework Preset** — **Next.js** (определится сам);
   - **Root Directory** → **Edit** → выберите папку `frontend` → **Continue**. Это обязательно: сайт лежит в `frontend/`.
4. Раскройте **Environment Variables** и добавьте две переменные (поле **Key** — имя, **Value** — значение, **Add**):

   | Key | Value |
   |---|---|
   | `NEXT_PUBLIC_API_URL` | адрес API из шага 1, без `/` в конце, например `https://program1908-aiid-expert-match-api.hf.space` |
   | `NEXT_PUBLIC_SITE_URL` | адрес сайта, например `https://aiid-expert-match.vercel.app` |

   `NEXT_PUBLIC_SITE_URL` нужен для превью ссылки в мессенджерах и соцсетях. Если его не задать, Vercel подставит
   основной домен проекта сам; задайте обязательно, если потом подключите свой домен.
5. **Deploy**. Через 1–2 минуты появится **Congratulations!**. Адрес сайта — **Continue to Dashboard** → блок **Domains**.

Сайт уже открывается, но поиск пока пишет «Сервер поиска недоступен»: API ещё не знает адрес сайта
и не пускает к себе запросы из браузера (защита CORS). Это следующий шаг.

## Шаг 3. Связать сайт и API

1. В Space на Hugging Face: **Settings** → **Variables and secrets** → **New variable**:
   - Name — `ALLOWED_ORIGINS`;
   - Value — адрес сайта из Vercel, например `https://aiid-expert-match.vercel.app`
     (с `https://`, без `/` в конце). Несколько адресов — через запятую. Чтобы ходить в этот API и с сайта, запущенного
     у себя на компьютере, допишите `,http://localhost:3000`.

   **Save**.
2. Space перезапустится сам. Если нет — меню **⋯** → **Restart Space**. Дождитесь **Running**.
3. Необязательно — превью-адреса Vercel. Каждая ветка и pull request получают свой адрес вида
   `https://aiid-expert-match-<что-то>.vercel.app`. Чтобы поиск работал и там, добавьте переменную
   `ALLOWED_ORIGIN_REGEX` со значением `https://aiid-expert-match-[a-z0-9-]+\.vercel\.app`.
4. Проверьте: откройте сайт, нажмите пример **SIEM в банке** — должна появиться выдача с процентами и обоснованиями.

## Как обновлять

- **Сайт** — сам: каждый `git push` в `main` на GitHub, и Vercel пересобирает сайт.
- **API** — вручную: Hugging Face не следит за GitHub. После `git push`: Space → **Settings** → **Factory rebuild**
  (пересборка с нуля; Dockerfile сверяет последний коммит на GitHub и берёт свежий код).
- **Поменяли переменные `NEXT_PUBLIC_*` в Vercel** — нужна пересборка: они встраиваются в сайт при сборке.
  Vercel → проект → **Deployments** → у последней сборки меню **⋯** → **Redeploy**.

## Если что-то не работает

| Что видно | В чём дело | Что сделать |
|---|---|---|
| На сайте «Сервер поиска недоступен», в консоли браузера (F12 → **Console**) — `blocked by CORS policy` | `ALLOWED_ORIGINS` не совпадает с адресом сайта | Сверьте адрес: `https://`, без `/` в конце, тот же домен, что в адресной строке. Перезапустите Space |
| «Сервер поиска недоступен», а `<адрес API>/api/health` не открывается | Space спит или ещё собирается | Откройте адрес Space и подождите 1–2 минуты — он проснётся |
| В Space статус **Build error** | Чаще всего оборвалась загрузка пакетов или модели | **Logs** → посмотрите последнюю ошибку → **Factory rebuild** |
| В Vercel **Build failed** | Не указана папка `frontend` | **Settings** → **Build and Deployment** → **Root Directory** = `frontend` → **Redeploy** |
| Превью ссылки показывает `localhost` | Не задан адрес сайта | Задайте `NEXT_PUBLIC_SITE_URL` → **Redeploy** |
| Ассистент пишет «Офлайн-режим» | Нет секрета `ANTHROPIC_API_KEY` или ключ неверный | Так задумано без ключа. С ключом — проверьте секрет в Space |

## Что важно знать про бесплатные тарифы

- Бесплатный Space засыпает, если к нему 48 часов никто не обращался. Первый запрос будит его за 1–2 минуты —
  перед показом проекта откройте `<адрес API>/api/health` заранее.
- Диск Space не постоянный: журнал отзывов 👍/👎 и загруженные CSV сбрасываются при перезапуске.
- Данные в проекте синтетические, контакты заведомо ненастоящие — публиковать безопасно.
- Ключ Claude нужен только API: добавляйте его в **Secrets** Space и никогда — в Vercel или в репозиторий.
