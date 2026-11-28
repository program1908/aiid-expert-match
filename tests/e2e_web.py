"""Сквозной сценарий в настоящем браузере: поиск → профиль → шорт-лист → ассистент → дашборд.

Запуск (бэкенд :8000 и фронтенд :3000 уже подняты, нужен Playwright из requirements-dev.txt и Edge или Chrome):
    .venv\\Scripts\\python.exe tests\\e2e_web.py [http://localhost:3000] [--width=1440] [--theme=light|dark]
Действия — как у пользователя: ввод запроса и Enter, клики по кнопкам, скачивание CSV. Печатает шаги и итог;
код выхода 1, если какой-то шаг не прошёл или в консоли браузера были ошибки.
"""
from __future__ import annotations

import csv
import io
import sys
import time

from playwright.sync_api import Page, expect, sync_playwright

args = [a for a in sys.argv[1:] if not a.startswith("--")]
URL = (args[0] if args else "http://localhost:3000").rstrip("/")
OPTS = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
WIDTH = int(OPTS.get("width", "1440"))
THEME = OPTS.get("theme", "light")
QUERY = "Нужен эксперт по кибербезопасности банков, желательно с опытом внедрения SIEM"

results: list[tuple[bool, str]] = []


def step(name: str, ok: bool, info: str = "") -> None:
    results.append((ok, name))
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + (f" — {info}" if info else ""))


def run(page: Page) -> None:
    started = time.perf_counter()

    # 1. поиск: запрос обычным языком, Enter — выдача с процентами и обоснованиями
    page.goto(f"{URL}/ru", wait_until="networkidle")
    page.locator("textarea").first.fill(QUERY)
    page.locator("textarea").first.press("Enter")
    page.wait_for_function("document.querySelector('section[data-results]')?.getAttribute('aria-busy') === 'false'",
                           timeout=20_000)
    cards = page.locator("section[data-results] article")
    expect(cards.first).to_be_visible()
    n = cards.count()
    names = cards.locator("h3").all_inner_texts()
    reasons = [cards.nth(i).locator("ul[lang] > li").count() for i in range(n)]
    step("поиск: топ-3 с обоснованием", n == 3 and all(2 <= r <= 3 for r in reasons), f"{', '.join(names)}; пунктов {reasons}")
    step("адрес хранит запрос", "q=" in page.url)

    # 2. «Подробнее» — панель поверх выдачи, оттуда — страница профиля с обоснованием под запрос
    first_name = names[0]
    cards.first.locator("footer a").first.click()
    sheet = page.locator("[data-slot=sheet-content]")
    expect(sheet.locator("h2")).to_contain_text(first_name, timeout=15_000)
    step("панель профиля открылась", "expert=" in page.url, first_name)
    page.keyboard.press("Escape")
    expect(sheet).to_have_count(0)
    step("Esc закрывает панель", "expert=" not in page.url)
    # «Подробнее» — настоящая ссылка: по ней же открывается отдельная страница профиля
    href = cards.first.locator("footer a").first.get_attribute("href") or ""
    page.goto(f"{URL}{href}", wait_until="networkidle")
    expect(page.locator("main h1:visible")).to_have_text(first_name, timeout=15_000)
    why = page.locator("main section").filter(has_text="Почему подходит").first
    step("страница профиля: обоснование и контакты",
         why.is_visible() and page.locator("main a[href^='mailto:']:visible").count() == 1, href.split("?")[0])

    # 3. шорт-лист: из профиля и из выдачи, сравнение, экспорт CSV
    page.locator("main").get_by_role("button", name="В шорт-лист").first.click()
    page.go_back(wait_until="networkidle")
    page.wait_for_function("document.querySelector('section[data-results]')?.getAttribute('aria-busy') === 'false'",
                           timeout=20_000)
    page.locator("section[data-results] article").nth(1).get_by_role("button", name="В шорт-лист").click()
    if WIDTH >= 1024:
        header_link = page.locator("header nav a[href='/ru/shortlist']")
        expect(header_link).to_contain_text("2")
        step("счётчик шорт-листа в шапке", True, " ".join(header_link.inner_text().split()))
        header_link.click()
    else:  # на телефоне пункты меню — в выезжающей панели, число — на кнопке меню
        menu = page.locator("header button[aria-label^='Открыть меню']")
        label = menu.get_attribute("aria-label") or ""
        step("счётчик шорт-листа на кнопке меню", "2" in label, label)
        menu.click()
        page.locator("[data-slot=sheet-content] a[href='/ru/shortlist']").click()
    expect(page.locator("#compare-title")).to_be_visible(timeout=15_000)
    page.wait_for_function("!document.querySelector('main .animate-pulse')", timeout=15_000)
    cols = page.locator("table thead th").count()
    step("сравнение двух экспертов", cols == 2, f"колонок {cols}")
    with page.expect_download() as dl:
        page.get_by_role("button", name="Скачать CSV").click()
    path = dl.value.path()
    text = open(path, encoding="utf-8-sig").read()
    rows = list(csv.DictReader(io.StringIO(text), delimiter=";"))
    step("экспорт CSV", len(rows) == 2 and rows[0]["name"] == first_name and rows[0]["match_percent"],
         f"{dl.value.suggested_filename}, строк {len(rows)}")

    # 4. ассистент (офлайн-режим без ключа): подсказка → срочность → эксперты в чате → «Подробнее»
    page.get_by_role("button", name="AI-ассистент").click()
    page.wait_for_selector("#assistant-input", timeout=15_000)
    badge = page.locator("[data-slot=sheet-content] header").inner_text()
    page.locator("[role=log] li button").first.click()
    page.get_by_role("button", name="В течение месяца").click(timeout=15_000)
    chat_links = page.locator("[role=log] ol > li:nth-child(4) ul li a")
    expect(chat_links.first).to_be_visible(timeout=15_000)
    step("ассистент подобрал экспертов", chat_links.count() >= 3,
         ("Офлайн-режим" if "Офлайн-режим" in badge else "Claude" if "Claude" in badge else "режим не виден"))
    target = chat_links.first.inner_text()
    chat_links.first.click()
    expect(page.locator("main h1:visible")).to_have_text(target, timeout=15_000)
    expect(page.locator("[data-slot=sheet-content]")).to_have_count(0)  # панель закрывается с анимацией
    step("«Подробнее» из чата открывает профиль и закрывает панель", True, target)

    # 5. дашборд: плитки, топ-5, график занятости с подсказкой
    if WIDTH >= 1024:
        page.locator("header nav").get_by_role("link", name="Дашборд").click()  # меню в шапке видно с 1024 px
    else:
        page.goto(f"{URL}/ru/dashboard")
    page.wait_for_selector(".recharts-bar-rectangle", timeout=15_000)
    tiles = page.locator("main dl > div").count()
    page.locator(".recharts-bar-rectangle").first.hover()
    tip = page.locator(".recharts-tooltip-wrapper").inner_text(timeout=5_000)
    step("дашборд: плитки и подсказка графика", tiles == 4 and "Всего" in tip, tip.splitlines()[0] if tip else "")

    print(f"\nсценарий занял {time.perf_counter() - started:.1f} с")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    errors: list[str] = []
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="msedge", headless=True)
        except Exception:
            browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": WIDTH, "height": 900}, color_scheme=THEME, accept_downloads=True,
                                  locale="ru-RU")
        page = ctx.new_page()
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        try:
            run(page)
        except Exception as exc:  # шаг упал по таймауту — дальше идти нет смысла
            step("сценарий прерван", False, str(exc).splitlines()[0])
        browser.close()
    step("ошибок в консоли браузера нет", not errors, "; ".join(errors[:3]))
    failed = [name for ok, name in results if not ok]
    print(f"Итого: {len(results) - len(failed)}/{len(results)} шагов" + (f", не прошли: {failed}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
