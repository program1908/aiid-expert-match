"""Проверка legacy-приложения (legacy/app.py) через streamlit.testing.AppTest (без браузера и без pytest).

Запуск:  .venv\\Scripts\\python.exe legacy\\check_app.py
(не test_*.py, чтобы pytest не собирал этот скрипт вместе с тестами API)
Отметки 👍/👎 пишутся во временный файл (AIID_FEEDBACK), results/feedback.csv не трогается.
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
FEEDBACK = Path(tempfile.mkdtemp()) / "feedback.csv"
os.environ["AIID_FEEDBACK"] = str(FEEDBACK)

from streamlit.testing.v1 import AppTest  # noqa: E402

from src.loader import load_experts  # noqa: E402

Q_SIEM = "Нужен эксперт по кибербезопасности банков, желательно с опытом внедрения SIEM"
Q_KZ = "Мұнай кен орындарын игеру және бұрғылау бойынша тәжірибелі сарапшы керек"
Q_EN = "Looking for a product manager with fintech experience to launch a mobile banking app"
checks: list[bool] = []


def ok(cond: bool, msg: str) -> None:
    checks.append(bool(cond))
    print(("  ✓ " if cond else "  ✗ ") + msg)


def cards(at) -> list[str]:
    return [m.value for m in at.markdown if 'class="xcard"' in m.value]


def card_ids(at) -> list[str]:
    return [b.key[5:] for b in at.button if b.key and b.key.startswith("down-")]


def run(at, label: str):
    t = time.perf_counter()
    at.run()
    dt = time.perf_counter() - t
    if at.exception:
        print(f"  ! исключение после «{label}»: {[e.value for e in at.exception]}")
    return dt


APP = ROOT / "legacy" / "app.py"
print("AppTest: legacy/app.py")
at = AppTest.from_file(str(APP), default_timeout=180)
cold = run(at, "старт")
ok(not at.exception, f"холодный старт без ошибок ({cold:.1f} с, включая загрузку модели)")
ok(any("AIID Expert Match" in m.value and "Работает офлайн" in m.value for m in at.markdown),
   "шапка с бейджами «Работает офлайн» и «Данные синтетические»")
ok(len(at.tabs) == 4, "4 вкладки: Поиск, Компетенции, Метрики, О проекте")
ok(len(at.get("plotly_chart")) >= 4, f"графики на вкладках: {len(at.get('plotly_chart'))}")
ok(not cards(at) and any('class="empty"' in m.value for m in at.markdown), "без запроса — подсказка, без карточек")
ok(len([b for b in at.button if b.key and b.key.startswith("ex-")]) == 6, "6 кнопок-примеров")

at.button(key="ex-0").click()
dt = run(at, "пример SIEM")
c = cards(at)
ok(len(c) == 3 and not at.exception, f"пример «SIEM в банке» → 3 карточки (повторный прогон {dt:.2f} с)")
ok(all("Почему подходит" in x and x.count("<li>") == 3 for x in c), "в каждой карточке 3 пункта обоснования")
ok(all('class="hl"' in x and "pill on" in x for x in c), "совпавшие навыки подсвечены в тексте и в тегах")
ok(all("%</span>" in x and 'class="meter"' in x for x in c), "крупный % совпадения с полосой")
ok(any("Найдено за" in m.value for m in at.markdown), "время ответа под результатами")
ok(any("Поняли запрос так" in m.value for m in at.markdown), "показано, как понят запрос")

at.session_state["k"] = 5
run(at, "k=5")
ok(len(cards(at)) == 5, "переключатель 3/5 → 5 карточек")
at.session_state["k"] = 3

at.text_area(key="query").input(Q_KZ)
run(at, "KZ")
kz = cards(at)
ok(kz and "Саласы" in kz[0] and "іздедіңіз" in kz[0], "казахский запрос → обоснование на казахском")

at.text_area(key="query").input(Q_EN)
run(at, "EN")
en = cards(at)
ok(en and "Industry" in en[0], "английский запрос → обоснование на английском")

at.text_area(key="query").input(Q_SIEM)
at.selectbox(key="industry").select("Телеком и ИТ")
run(at, "фильтр отрасли")
ok(cards(at) and all("Телеком и ИТ" in x for x in cards(at)), "фильтр по отрасли")
at.selectbox(key="industry").select("Все отрасли")
at.toggle(key="use_avail").set_value(False)
run(at, "без занятости")
ok(not at.exception and len(cards(at)) == 3, "переключатель «учитывать занятость»")
at.toggle(key="use_avail").set_value(True)
run(at, "с занятостью")

before = card_ids(at)
at.button(key=f"down-{before[0]}").click()
run(at, "👎")
after = card_ids(at)
ok(FEEDBACK.exists() and ",down," in FEEDBACK.read_text(encoding="utf-8"), "👎 записан в feedback.csv")
ok(before[0] not in after and len(after) == 3, f"👎 скрыл {before[0]}, его место занял следующий")
ok(any("скрыт" in t.value for t in at.toast), "уведомление о скрытии (toast)")

# новая сессия браузера = обновление страницы: скрытие не переносится, отзыв в CSV остаётся
fresh = AppTest.from_file(str(APP), default_timeout=180)
fresh.session_state["query"] = Q_SIEM
run(fresh, "новая сессия")
ok(before[0] in card_ids(fresh) and ",down," in FEEDBACK.read_text(encoding="utf-8"),
   f"после обновления страницы {before[0]} снова виден, отзыв 👎 сохранён в CSV")

at.button(key="restore").click()
run(at, "вернуть")
ok(before[0] in card_ids(at), "«Вернуть скрытых» возвращает эксперта")

first = card_ids(at)[0]
at.button(key=f"up-{first}").click()
run(at, "👍")
up_btn = at.button(key=f"up-{first}")
ok(up_btn.disabled and "✓" in up_btn.label and ",up," in FEEDBACK.read_text(encoding="utf-8"),
   "👍 записан, кнопка стала «✓ Подходит»")

at.text_area(key="query").input("квантовая гравитация в балете")
run(at, "бессмыслица")
ok(any("Сильных совпадений нет" in w.value for w in at.warning), "запрос без совпадений → честное предупреждение")

at.text_area(key="query").input("???")
run(at, "без слов")
ok(not cards(at) and any("нет слов" in i.value for i in at.info), "запрос без слов («???») → подсказка, а не случайные эксперты")

ok(len(at.dataframe) >= 1, "таблица метрик на вкладке «Метрики»")
ok(any("О проекте" in t.label for t in at.tabs), "вкладка «О проекте»")

# своя база: имитируем загруженный CSV (сам разбор CSV проверен в ШАГЕ 1)
df = load_experts().head(110).copy()
at.session_state["base_key"] = "csv-test"
at.session_state["base_name"] = "test.csv"
at.session_state["base_df"] = df
at.text_area(key="query").input(Q_SIEM)
run(at, "своя база")
ok(any("110 экспертов" in m.value and "своя база" in m.value for m in at.markdown) and len(cards(at)) == 3,
   "своя база из CSV: 110 экспертов, поиск работает")

print(f"\nИтого: {sum(checks)}/{len(checks)} проверок пройдено")
sys.exit(0 if all(checks) else 1)
