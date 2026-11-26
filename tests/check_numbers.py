"""Сверка цифр в README.md и PITCH.md с results/metrics.json, базой и словарём.

Запуск:  .venv\\Scripts\\python.exe tests\\check_numbers.py
Каждая строка-ожидание выводится из источника данных и ищется в тексте документа дословно.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.loader import load_experts  # noqa: E402
from src.synonyms import GROUPS, SynonymIndex  # noqa: E402


def f2(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def thousands(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def main() -> None:
    m = json.load(open(ROOT / "results" / "metrics.json", encoding="utf-8"))
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    pitch = (ROOT / "PITCH.md").read_text(encoding="utf-8")
    df = load_experts()
    syn = SynonymIndex()

    checks: list[tuple[str, str, bool, bool]] = []   # (что, строка, ищем в README, ищем в PITCH)
    for key, title in (("reference", "эталоны"), ("dev", "dev"), ("control", "контрольные")):
        b, a = m["sets"][key]["variants"]["tfidf"], m["sets"][key]["variants"]["hybrid"]
        checks.append((f"{title}: прошли", f"{b['passed']}/{b['total']} → **{a['passed']}/{a['total']}**", True, True))
        checks.append((f"{title}: MRR", f"{f2(b['mrr'])} → **{f2(a['mrr'])}**", True, True))
        checks.append((f"{title}: nDCG@5", f"{f2(b['ndcg5'])} → **{f2(a['ndcg5'])}**", True, True))
    ref = m["sets"]["reference"]["variants"]
    checks.append(("эталоны: P@3", f"P@3 {f2(ref['tfidf']['p3'])} → {f2(ref['hybrid']['p3'])}", False, True))
    lo, hi = ref["tfidf"]["ci95"]["mrr"]
    checks.append(("95% интервал MRR TF-IDF", f"{f2(lo)}–{f2(hi)}", True, False))
    ctl = m["sets"]["control"]["variants"]
    for k, label in (("hybrid_no_synonyms", "без словаря"), ("hybrid_no_model", "без модели"),
                     ("embeddings", "только эмбеддинги")):
        checks.append((f"абляция: {label}", f"{label} {ctl[k]['passed']}/{ctl[k]['total']}", True, True))
    ms = [m["sets"][s]["variants"]["hybrid"]["avg_ms"] for s in ("reference", "dev", "control")]
    checks.append(("скорость гибрида", f"{int(min(ms))}–{round(max(ms))} мс", True, True))
    w = m["config"]["weights"]
    checks.append(("вес BM25", f2(w["bm25"]), True, True))
    checks.append(("вес char / семантики", f2(w["char"]), True, True))
    av = m["config"]["availability_factors"]
    checks.append(("занятость: частично", f"×{f2(av['частично занят'])}", True, True))
    checks.append(("занятость: занят", f"×{f2(av['занят'])}", True, True))
    checks.append(("экспертов", f"{len(df)} экспертов", True, True))
    checks.append(("отраслей", f"{df['industry'].nunique()} отраслей", True, True))
    checks.append(("навыков", f"{df['skills_list'].explode().nunique()} навыков", True, True))
    checks.append(("понятий словаря", f"{len(GROUPS)} понятий", True, True))
    checks.append(("вариантов словаря", f"{thousands(sum(len(v) for v in syn.variants.values()))} вариант", True, True))
    fin, agro = int((df.industry == "Финансы и банки").sum()), int((df.industry == "Агросектор").sum())
    checks.append(("дашборд: финансы и агро", f"{fin} экспертов по финансам и всего {agro}", False, True))

    bad = 0
    print(f"{'что':28s} {'ожидаемая строка':40s} README  PITCH")
    for what, needle, in_readme, in_pitch in checks:
        r = ("✓" if needle in readme else "✗") if in_readme else "·"
        p = ("✓" if needle in pitch else "✗") if in_pitch else "·"
        bad += (r == "✗") + (p == "✗")
        print(f"{what:28s} {needle:40s} {r:^6s}  {p:^5s}")
    print(f"\nРасхождений: {bad}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
