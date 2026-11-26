"""Стресс-тест «живой запрос жюри»: 15 разных запросов, топ-3 и время (поиск + обоснования, как в приложении).

Запуск:  .venv\\Scripts\\python.exe tests\\stress_test.py
Отчёт:   results/stress_test.md

Запросы и критерии «хорошей выдачи» записаны до первого прогона. Критерий проверяет факты профиля
(навыки/отрасль) у топ-3; для запросов без смысла ожидается честный низкий процент (< 30%, предупреждение в UI).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.explain import detect_lang, explain_results  # noqa: E402
from src.search import ExpertSearch  # noqa: E402

FIN, OIL = "Финансы и банки", "Нефть и газ"


def has(*skills):
    return lambda top: any(set(skills) & set(r.expert["skills_list"]) for r in top)


def weak(top):
    return bool(top) and top[0].match_percent < 30


QUERIES = [
    ("короткий", "SIEM", has("SIEM")),
    ("короткий, аббревиатура", "ИБ банк",
     lambda t: "кибербезопасность" in t[0].expert["skills_list"] and t[0].expert["industry"] == FIN),
    ("короткий", "юрист по персональным данным",
     lambda t: any({"юриспруденция", "защита персональных данных"} <= set(r.expert["skills_list"]) for r in t)),
    ("опечатки", "эксперт по кибербезапастности и пентесту", has("пентест")),
    ("опечатки", "аналтик данных power bi дашборды для ритейла", has("Power BI", "визуализация данных", "Tableau")),
    ("длинный", "Мы строим новый распределительный склад под Алматы, хотим сразу внедрить систему управления "
                "складом и выстроить доставку по городу, нужен человек с практическим опытом таких запусков",
     has("WMS", "складская логистика", "последняя миля", "оптимизация маршрутов")),
    ("казахский", "Ауыл шаруашылығында дрондар мен дәл егіншілік бойынша маман керек",
     has("агродроны", "точное земледелие")),
    ("казахский", "Банкке ақпараттық қауіпсіздік бойынша сарапшы керек",
     lambda t: "кибербезопасность" in t[0].expert["skills_list"] and t[0].expert["industry"] == FIN),
    ("английский", "We need an ESG consultant to prepare our first sustainability report", has("ESG-отчетность")),
    ("английский", "Data engineer with Kafka and Spark experience", has("Kafka", "Apache Spark")),
    ("смешанный RU/EN", "DevOps инженер, Kubernetes, перенос в облако AWS",
     has("Kubernetes", "AWS", "облачная миграция")),
    ("странный", "нужен кто-то по нефти и ИИ",
     lambda t: any("машинное обучение" in r.expert["skills_list"] and r.expert["industry"] == OIL for r in t)),
    ("странный, размытый", "человек, который разбирается во всём понемногу", weak),
    ("без совпадений", "кондитер для свадебного торта", weak),
    ("без слов", "???", weak),
]


def main() -> None:
    eng = ExpertSearch()
    eng.search("прогрев")
    lines = ["# Стресс-тест «живой запрос жюри»", "",
             f"База: {eng.n} экспертов (синтетика), модель: {'да' if eng.has_model else 'нет'}. "
             "Время — поиск + обоснования, как в приложении.", ""]
    good, times = 0, []
    for i, (style, query, expect) in enumerate(QUERIES, 1):
        t0 = time.perf_counter()
        results, info = eng.search_with_info(query, k=3)
        exps = explain_results(eng, results, info)
        ms = (time.perf_counter() - t0) * 1000
        times.append(ms)
        ok = bool(expect(results))
        good += ok
        mark = "✓" if ok else "✗"
        lines.append(f"## {i}. [{style}] «{query}» — {mark} · {ms:.0f} мс · язык обоснования: {detect_lang(query)}")
        if info.concepts or info.corrections:
            lines.append(f"Понятия: {', '.join(info.concepts) or '—'}"
                         + (f"; исправлено: {', '.join(f'{a}→{b}' for a, b in info.corrections)}"
                            if info.corrections else ""))
        if results and results[0].match_percent < 30:
            lines.append("⚠ В приложении: «Сильных совпадений нет — показаны ближайшие по смыслу эксперты».")
        for r, ex in zip(results, exps):
            e = r.expert
            lines.append(f"- {r.rank}. **{r.match_percent}%** {e['id']} {e['name']} — {e['title']} · {e['industry']} · "
                         f"{e['availability']}")
            lines.append(f"  - {ex.bullets[0]}")
        lines.append("")
    lines.insert(4, f"**Итог: хорошая выдача в {good} из {len(QUERIES)}; время {min(times):.0f}–{max(times):.0f} мс, "
                    f"в среднем {sum(times) / len(times):.0f} мс.**")
    lines.insert(5, "")
    out = ROOT / "results" / "stress_test.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
