"""Скриншоты приложения в настоящем браузере (Playwright + установленный Edge, без скачивания браузеров).

Запуск (сервер уже поднят):  .venv\\Scripts\\python.exe tests\\screenshots.py http://localhost:8765
Результат: results/screenshots/*.png — 1366×768 (ноутбук) и 390×844 (телефон).
"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "screenshots"
URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765"


def settle(page, ms: int = 900) -> None:
    page.wait_for_timeout(ms)


def full_shot(page, path: Path, width: int, height: int = 2600) -> None:
    """У Streamlit своя внутренняя прокрутка, поэтому «во всю страницу» = временно высокое окно."""
    page.set_viewport_size({"width": width, "height": height})
    settle(page, 1200)
    page.screenshot(path=path)


def wait_app(page) -> None:
    page.wait_for_selector(".hero", timeout=90_000)
    page.wait_for_selector('[data-testid="stStatusWidget"]', state="detached", timeout=60_000)
    settle(page)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)

        # ---------- ноутбук 1366×768
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        page.goto(URL)
        try:
            page.wait_for_selector(".boot", timeout=20_000)
            settle(page, 1500)
            page.screenshot(path=OUT / "01_loading_1366.png")
            print("01_loading_1366.png — экран загрузки")
        except Exception:
            print("экран загрузки не пойман (модель уже была в памяти)")
        wait_app(page)
        page.screenshot(path=OUT / "02_home_1366.png")
        page.get_by_text("Пример: SIEM в банке").click()
        page.wait_for_selector(".xcard", timeout=30_000)
        wait_app(page)
        page.screenshot(path=OUT / "03_results_1366.png")
        full_shot(page, OUT / "03_results_1366_full.png", 1366)

        page.get_by_role("tab", name="📊 Компетенции").click()
        page.wait_for_selector(".js-plotly-plot", timeout=30_000)
        full_shot(page, OUT / "04_dashboard_1366_full.png", 1366, 1500)

        page.get_by_role("tab", name="📈 Метрики").click()
        full_shot(page, OUT / "05_metrics_1366_full.png", 1366, 1500)
        page.set_viewport_size({"width": 1366, "height": 768})
        print("ноутбук: 02_home, 03_results, 04_dashboard, 05_metrics")

        # ---------- телефон 390×844
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True)
        m = ctx.new_page()
        m.goto(URL)
        wait_app(m)
        m.screenshot(path=OUT / "06_home_390.png")
        m.get_by_text("Мысал: мұнай кен орны").click()
        m.wait_for_selector(".xcard", timeout=30_000)
        wait_app(m)
        m.locator(".xcard").first.scroll_into_view_if_needed()
        settle(m, 600)
        m.screenshot(path=OUT / "07_results_390.png")
        m.get_by_role("tab", name="📊 Компетенции").click()
        m.wait_for_selector(".js-plotly-plot", timeout=30_000)
        full_shot(m, OUT / "08_dashboard_390_full.png", 390, 2400)
        print("телефон: 06_home_390, 07_results_390, 08_dashboard_390")
        browser.close()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
