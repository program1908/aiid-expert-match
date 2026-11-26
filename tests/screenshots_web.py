"""Скриншоты нового фронтенда (Next.js) в настоящем браузере: Playwright + установленный Edge.

Запуск (бэкенд :8000 и фронтенд :3000 уже подняты):
    .venv\\Scripts\\python.exe tests\\screenshots_web.py [http://localhost:3000] [--locales=ru,kz,en]
                                                          [--only=home|search|catalog|expert|shortlist|assistant|base|dashboard|metrics|about]
                                                          [--sizes=1440x900,768x1024,390x844]
Результат в results/screenshots/v2/ — 1440×900 и 390×844, светлая и тёмная тема:
    home_<ширина>_<тема>[_<язык>].png          главная (ШАГ 2)
    search_<запрос>_<ширина>_<тема>[_<язык>].png  выдача: SIEM, казахский, курьеры (ШАГ 3); *_full.png — вся страница
    catalog_<ширина>_<тема>[_<язык>].png       каталог /experts (ШАГ 4)
    expert_<ширина>_<тема>[_<язык>].png        профиль E102, открытый с казахского запроса (ШАГ 4)
    sheet_<ширина>_<тема>[_<язык>].png         выезжающая панель «Подробнее» в выдаче SIEM (ШАГ 4)
    shortlist_<ширина>_<тема>[_<язык>].png     шорт-лист из трёх экспертов и сравнение (ШАГ 5)
    assistant_<ширина>_<тема>.png              офлайн-ассистент: подсказка → срочность → эксперты в чате (ШАГ 6, только ru)
    base_<ширина>_<тема>[_<язык>].png          своя база (CSV из 110 экспертов): плашка под шапкой и выдача SIEM по ней
    dashboard_<ширина>_<тема>[_<язык>].png     дашборд: плитки, топ-5, занятость по отраслям (ШАГ 7); *_full.png
    metrics_<ширина>_<тема>[_<язык>].png       метрики: до → после, история версий, варианты (ШАГ 7); *_full.png
    about_<ширина>_<тема>[_<язык>].png         «О проекте»: схема поиска, состав, лицензии (ШАГ 7); *_full.png
Заодно печатает ошибки консоли браузера, проверяет горизонтальную прокрутку, что у выдачи есть карточки
с обоснованием из 2–3 пунктов и что плавающая кнопка ассистента в конце страницы ничего не закрывает.
"""
from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path
from urllib.parse import urlencode

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "screenshots" / "v2"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
URL = (args[0] if args else "http://localhost:3000").rstrip("/")
OPTS = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
LOCALES = OPTS.get("locales", "ru").split(",")
ONLY = OPTS.get("only")
API = OPTS.get("api", "http://localhost:8000").rstrip("/")
# --sizes=1440x900,768x1024,390x844 — свой набор ширин (по умолчанию десктоп и телефон)
SIZES = [tuple(int(v) for v in x.split("x")) for x in OPTS.get("sizes", "1440x900,390x844").split(",")]
THEMES = ["light", "dark"]
# три проверочных запроса ШАГА 3: те же тексты, что у кнопок-примеров (frontend/src/lib/examples.ts)
QUERIES = {
    "siem": {"q": "Нужен эксперт по кибербезопасности банков, желательно с опытом внедрения SIEM"},
    "kazakh": {"q": "Мұнай кен орындарын игеру және бұрғылау бойынша тәжірибелі сарапшы керек"},
    "couriers": {"q": "Курьеры ездят как попало, бензина уходит море, заказы опаздывают. "
                      "Нужен тот, кто выстроит маршруты по-умному", "k": "5"},
}


# Плавающая кнопка «AI-ассистент» в конце прокрутки: какой текст или интерактивный элемент страницы под ней.
# Пусто — отступ подвала хватает. Пока открыта панель (Sheet), не проверяется: кнопка скрыта, прокрутка заблокирована.
FAB_OVERLAP_JS = """() => {
  const fab = document.querySelector('button.fixed.bottom-4');
  if (!fab || getComputedStyle(fab).visibility === 'hidden' || document.querySelector('[role=dialog]')) return null;
  window.scrollTo(0, document.documentElement.scrollHeight);
  const r = fab.getBoundingClientRect();
  const hits = (q) => q.width > 1 && q.height > 1 && q.right > r.left && q.left < r.right && q.bottom > r.top && q.top < r.bottom;
  // Chromium отдаёт координаты и для неотрисованного (закрытый <details>, visibility: hidden) — такое не считается
  const shown = (el) => !el || el.checkVisibility({ checkVisibilityCSS: true, contentVisibilityAuto: true });
  const out = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const n = walker.currentNode;
    if (!n.textContent.trim() || fab.contains(n) || !shown(n.parentElement)) continue;
    const range = document.createRange();
    range.selectNodeContents(n);
    if ([...range.getClientRects()].some(hits)) out.add(n.textContent.trim().slice(0, 40));
  }
  for (const el of document.querySelectorAll('a, button, input, select, textarea, summary, [tabindex="0"]')) {
    if (el === fab || fab.contains(el) || !shown(el)) continue;
    if (hits(el.getBoundingClientRect())) out.add('<' + el.tagName.toLowerCase() + '>');
  }
  return [...out];
}"""


def check(page: Page, name: str, theme: str, console: list[str], problems: list[str]) -> str:
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    is_dark = page.evaluate("document.documentElement.classList.contains('dark')")
    covered = page.evaluate(FAB_OVERLAP_JS)
    if overflow > 0:
        problems.append(f"{name}: горизонтальная прокрутка {overflow}px")
    if is_dark != (theme == "dark"):
        problems.append(f"{name}: тема не применилась")
    if covered:
        problems.append(f"{name}: кнопка ассистента закрывает в конце страницы: {covered}")
    problems.extend(f"{name}: {line}" for line in console)
    fab = "—" if covered is None else "ничего"
    return f"dark={is_dark}, горизонтальный перелив={overflow}px, под кнопкой ассистента: {fab}"


def shoot_home(page: Page, name: str) -> str:
    # данные о базе пришли из API (или показано сообщение, что API недоступен)
    page.wait_for_function("document.querySelector('[aria-live=polite]')?.textContent.trim().length > 0",
                           timeout=15_000)
    page.wait_for_timeout(900)          # входные анимации hero
    page.screenshot(path=OUT / name)
    page.screenshot(path=OUT / name.replace(".png", "_full.png"), full_page=True)
    return "«" + page.locator("[aria-live=polite]").first.inner_text() + "»"


def shoot_search(page: Page, name: str, problems: list[str]) -> str:
    section = page.locator("section[data-results]")
    page.wait_for_function("document.querySelector('section[data-results]')?.getAttribute('aria-busy') === 'false'",
                           timeout=15_000)
    page.wait_for_timeout(1300)         # появление карточек и заполнение полос
    cards = section.locator("article")
    n = cards.count()
    reasons = [cards.nth(i).locator("ul[lang] > li").count() for i in range(n)]
    if not n or any(not 2 <= r <= 3 for r in reasons):
        problems.append(f"{name}: карточек {n}, пунктов обоснования {reasons}")
    # выдача сразу под панелью: заголовок «Подходящие эксперты» у верхнего края, шапка его не закрывает
    page.evaluate("window.scrollTo(0, document.querySelector('section[data-results]').getBoundingClientRect().top"
                  " + scrollY - 80)")
    page.wait_for_timeout(200)
    page.screenshot(path=OUT / name)
    page.screenshot(path=OUT / name.replace(".png", "_full.png"), full_page=True)
    meta = section.locator("h2 + p").inner_text().replace("\n", " · ")
    names = ", ".join(cards.nth(i).locator("h3").inner_text() for i in range(n))
    return f"{meta}; {names}"


def shoot_catalog(page: Page, name: str, problems: list[str]) -> str:
    page.wait_for_selector("main ul > li h2 a", timeout=15_000)
    page.wait_for_timeout(400)
    n = page.locator("main ul > li h2 a").count()
    if n != 12:
        problems.append(f"{name}: в каталоге {n} карточек вместо 12")
    page.screenshot(path=OUT / name)
    page.screenshot(path=OUT / name.replace(".png", "_full.png"), full_page=True)
    return page.locator("main [aria-live=polite]").first.inner_text()


def shoot_expert(page: Page, name: str, problems: list[str]) -> str:
    # профиль загружен: виден блок «Связаться» (на телефоне — в основной колонке, на десктопе — справа)
    page.wait_for_selector("main a[href^='mailto:']:visible", timeout=15_000)
    page.wait_for_timeout(1200)                                     # полоса совпадения
    links = page.locator("main a[href^='mailto:']:visible, main a[href^='tel:']:visible, main a[href^='https://t.me/']:visible")
    if links.count() != 3 or not page.locator("main [role=note]:visible").count():
        problems.append(f"{name}: нет трёх ссылок связи или плашки «контакты вымышленные»")
    page.screenshot(path=OUT / name)
    page.screenshot(path=OUT / name.replace(".png", "_full.png"), full_page=True)
    return page.locator("main h1").inner_text()


def shoot_sheet(page: Page, name: str, problems: list[str]) -> str:
    page.wait_for_function("document.querySelector('section[data-results]')?.getAttribute('aria-busy') === 'false'",
                           timeout=15_000)
    page.locator("section[data-results] article").first.locator("footer a").first.click()
    page.wait_for_selector("[data-slot=sheet-content] h3", timeout=15_000)
    page.wait_for_timeout(1200)
    if "expert=" not in page.url:
        problems.append(f"{name}: панель открылась без ?expert= в адресе")
    page.screenshot(path=OUT / name)
    return page.locator("[data-slot=sheet-content] h2").inner_text()


def shoot_shortlist(page: Page, name: str, problems: list[str]) -> str:
    page.wait_for_selector("#compare-title", timeout=15_000)
    page.wait_for_function("!document.querySelector('main .animate-pulse')", timeout=15_000)
    page.wait_for_timeout(400)
    cols = page.locator("table thead th").count()
    if cols != 3:
        problems.append(f"{name}: в сравнении {cols} колонок вместо 3")
    page.screenshot(path=OUT / name)
    page.screenshot(path=OUT / name.replace(".png", "_full.png"), full_page=True)
    return page.locator("main p").first.inner_text()


# шорт-лист в localStorage до загрузки страницы: три эксперта из выдачи SIEM и последний поиск
SHORTLIST_INIT = """(() => {
  const q = %s;
  const mk = (id, name, initials, color, title, industry, p) =>
    ({ id, name, initials, avatar_color: color, title, industry, query: q, match_percent: p, reasons: [], added_at: "2026-11-25T10:00:00Z" });
  localStorage.setItem("aiid-shortlist:v1", JSON.stringify([
    mk("E011", "Салтанат Тулегенова", "СТ", "#0F766E", "Эксперт по информационной безопасности", "Финансы и банки", 100),
    mk("E118", "Евгений Ткаченко", "ЕТ", "#A21CAF", "Эксперт по информационной безопасности", "Ритейл и e-commerce", 99),
    mk("E126", "Салтанат Оспанова", "СО", "#7C3AED", "Руководитель SOC", "Финансы и банки", 96),
  ]));
  localStorage.setItem("aiid-last-search:v1", JSON.stringify({ query: q, useAvailability: true, at: "2026-11-25T10:00:00Z" }));
})()""" % json.dumps(QUERIES["siem"]["q"], ensure_ascii=False)

def shoot_assistant(page: Page, name: str, problems: list[str]) -> str:
    """Офлайн-ассистент (без ключа): подсказка про SIEM → «В течение месяца» → карточки экспертов в чате."""
    page.get_by_role("button", name="AI-ассистент").click()
    page.wait_for_selector("#assistant-input", timeout=15_000)
    page.locator("[role=log] li button").first.click()                  # первая подсказка
    page.wait_for_selector("[role=log] li button:has-text('В течение месяца')", timeout=15_000)
    page.get_by_role("button", name="В течение месяца").click()
    page.wait_for_selector("[role=log] ol > li:nth-child(4) ul li a", timeout=15_000)
    page.wait_for_timeout(500)
    badge = page.locator("[data-slot=sheet-content] header").inner_text()
    if "Офлайн-режим" not in badge and "Claude" not in badge:
        problems.append(f"{name}: в шапке чата не видно режима")
    page.screenshot(path=OUT / name)
    return badge.replace("\n", " · ")


def own_csv(n: int = 110) -> str:
    """Своя база для снимка: n экспертов демо-базы с другими именами — видно, что выдача из неё."""
    rows = list(csv.reader(io.StringIO((ROOT / "data" / "experts.csv").read_text(encoding="utf-8"))))
    i = rows[0].index("name")
    for k, row in enumerate(rows[1: n + 1], 1):
        row[i] = f"Загруженный Эксперт {k:03d}"
    buf = io.StringIO()
    csv.writer(buf).writerows(rows[: n + 1])
    return buf.getvalue()


UPLOAD_JS = """async ([api, csv]) => {
  const fd = new FormData();
  fd.append('file', new Blob([csv], { type: 'text/csv' }), 'my-experts.csv');
  const u = await (await fetch(api + '/api/upload-csv', { method: 'POST', body: fd })).json();
  localStorage.setItem('aiid-base:v1', JSON.stringify({ id: u.base, name: u.filename, experts: u.experts }));
  return u.base;
}"""


def shoot_base(page: Page, name: str, problems: list[str]) -> str:
    """Своя база: загрузка CSV, выбор её для всего приложения, выдача SIEM по ней и плашка под шапкой."""
    page.evaluate(UPLOAD_JS, [API, own_csv()])
    page.reload(wait_until="networkidle")
    page.wait_for_function("document.querySelector('section[data-results]')?.getAttribute('aria-busy') === 'false'",
                           timeout=15_000)
    page.wait_for_timeout(1300)
    bar = " | ".join(page.locator("header.sticky ~ section").first.inner_text().splitlines())
    names = page.locator("section[data-results] article h3").all_inner_texts()
    if "110" not in bar or not names or not all(n.startswith("Загруженный Эксперт") for n in names):
        problems.append(f"{name}: плашка «{bar}», выдача {names}")
    page.screenshot(path=OUT / name)
    return f"{bar}; {', '.join(names)}"


def shoot_dashboard(page: Page, name: str, problems: list[str]) -> str:
    page.wait_for_selector("main dl dt", timeout=15_000)
    page.wait_for_selector(".recharts-bar-rectangle", timeout=15_000)
    page.wait_for_timeout(1200)                                     # анимация полос recharts
    tiles = page.locator("main dl > div").count()
    ticks = page.locator(".recharts-yAxis .recharts-cartesian-axis-tick").count()
    # подписи отраслей у оси Y не вылезают за левый край графика (перенос по словам на телефоне)
    # recharts 3 выносит подписи делений в отдельный слой svg — ищем все text внутри поверхности графика
    clipped = page.evaluate("""[...document.querySelectorAll('svg.recharts-surface text')]
        .filter(t => t.getBoundingClientRect().left < t.closest('svg').getBoundingClientRect().left - 1).length""")
    if tiles != 4 or ticks < 2 or clipped:
        problems.append(f"{name}: плиток {tiles}, отраслей на графике {ticks}, обрезанных подписей {clipped}")
    page.screenshot(path=OUT / name)
    page.screenshot(path=OUT / name.replace(".png", "_full.png"), full_page=True)
    values = page.locator("main dl dd > span:first-child, main dl dd p span:first-child").all_inner_texts()
    return f"плитки {values}, отраслей на графике {ticks}"


def shoot_metrics(page: Page, name: str, problems: list[str]) -> str:
    page.wait_for_selector("#before-after", timeout=15_000)
    page.wait_for_timeout(300)
    cards = page.locator("section[aria-labelledby=before-after] article").count()
    versions = page.locator("section[aria-labelledby=history] ol > li").count()
    note = page.locator("main p:has(svg.lucide-info)").first.inner_text()
    if cards != 3 or versions != 3 or "25.11" not in note:
        problems.append(f"{name}: карточек до/после {cards}, версий {versions}, пометка про control: «{note}»")
    page.screenshot(path=OUT / name)
    page.screenshot(path=OUT / name.replace(".png", "_full.png"), full_page=True)
    return note


def shoot_about(page: Page, name: str, problems: list[str]) -> str:
    page.wait_for_selector("#pipeline", timeout=15_000)
    steps = page.locator("section[aria-labelledby=pipeline] ol > li").count()
    if steps != 4:
        problems.append(f"{name}: шагов в схеме {steps} вместо 4")
    page.screenshot(path=OUT / name)
    page.screenshot(path=OUT / name.replace(".png", "_full.png"), full_page=True)
    return f"шагов {steps}"


SHOOT = {"home": lambda page, name, problems: shoot_home(page, name), "search": shoot_search,
         "catalog": shoot_catalog, "expert": shoot_expert, "sheet": shoot_sheet, "shortlist": shoot_shortlist,
         "assistant": shoot_assistant, "base": shoot_base, "dashboard": shoot_dashboard, "metrics": shoot_metrics, "about": shoot_about}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    # (имя файла, путь после /<язык>, тип снимка)
    pages = ([("home", "", "home")] if ONLY in (None, "home") else []) + \
            ([(f"search_{qid}", "?" + urlencode(p), "search") for qid, p in QUERIES.items()]
             if ONLY in (None, "search") else []) + \
            ([("catalog", "/experts", "catalog")] if ONLY in (None, "catalog") else []) + \
            ([("expert", "/experts/E102?" + urlencode({"q": QUERIES["kazakh"]["q"]}), "expert"),
              ("sheet", "?" + urlencode(QUERIES["siem"]), "sheet")] if ONLY in (None, "expert") else []) + \
            ([("shortlist", "/shortlist", "shortlist")] if ONLY in (None, "shortlist") else []) + \
            ([("assistant", "/experts", "assistant")] if ONLY in (None, "assistant") and LOCALES == ["ru"] else []) + \
            ([("base", "?" + urlencode(QUERIES["siem"]), "base")] if ONLY in (None, "base") else []) +             [(k, f"/{k}", k) for k in ("dashboard", "metrics", "about") if ONLY in (None, k)]
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        for locale in LOCALES:
            for prefix, qs, kind in pages:
                for width, height in SIZES:
                    for theme in THEMES:
                        ctx = browser.new_context(viewport={"width": width, "height": height}, color_scheme=theme,
                                                  locale="ru-RU", device_scale_factor=1)
                        if kind == "shortlist":
                            ctx.add_init_script(SHORTLIST_INIT)
                        page = ctx.new_page()
                        console: list[str] = []
                        page.on("console", lambda m: console.append(f"{m.type}: {m.text}")
                                if m.type in ("error", "warning") else None)
                        page.on("pageerror", lambda e: console.append(f"pageerror: {e}"))
                        page.goto(f"{URL}/{locale}{qs}", wait_until="networkidle")
                        page.evaluate("document.fonts.ready")
                        suffix = "" if locale == "ru" else f"_{locale}"
                        name = f"{prefix}_{width}_{theme}{suffix}.png"
                        info = SHOOT[kind](page, name, problems)
                        print(f"{name}: {check(page, name, theme, console, problems)}, {info}")
                        ctx.close()
        browser.close()
    print(f"\nСохранено в {OUT.relative_to(ROOT)}")
    print("Замечания:" if problems else "Замечаний нет: ошибок в консоли нет, горизонтальной прокрутки нет.")
    for pr in problems:
        print("  -", pr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
