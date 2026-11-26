"""ШАГ 3. Метрики «до/после»: эталонные запросы + контрольные перефразировки.

Запуск:  .venv\\Scripts\\python.exe evaluate.py
Результат: results/metrics.json (UTF-8) и таблицы в консоли.

Варианты:
  tfidf                  — TF-IDF по словам, без стемминга и синонимов («до»)
  bm25                   — BM25 по основам слов, без синонимов и исправления опечаток
  embeddings             — только косинус эмбеддингов model2vec
  hybrid_no_synonyms     — гибрид (BM25-покрытие + char + эмбеддинги) без словаря синонимов
  hybrid_no_model        — гибрид со словарём, но без эмбеддингов
  hybrid                 — полный гибрид со словарём и учётом занятости («после», как в продукте)
  hybrid_no_availability — то же без множителей занятости (справочно: «цена» учёта занятости)

Наборы не смешиваются:
  reference — data/reference_queries.csv (эталоны, 7 шт.);
  dev       — data/dev_queries.csv (20 перефразировок для подстройки весов, src/make_dev_queries.py);
  control   — data/paraphrase_queries.csv (20 контрольных перефразировок, src/make_paraphrases.py;
              только для замера, под них ничего не подстраивается).
Оба набора перефразировок зафиксированы до первого прогона.

    evaluate.py [--out results/metrics.json]
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from src.config import MODEL_ID
from src.loader import REFERENCE_CSV, ROOT, load_reference
from src.metrics import METRICS, aggregate, bootstrap_ci, first_relevant_rank, query_metrics
from src.search import ExpertSearch, SearchResult
from src.textproc import stems

DEV_CSV = ROOT / "data" / "dev_queries.csv"
CONTROL_CSV = ROOT / "data" / "paraphrase_queries.csv"
RESULTS_JSON = ROOT / "results" / "metrics.json"
SETS = {"reference": ("ЭТАЛОННЫЕ ЗАПРОСЫ", REFERENCE_CSV),
        "dev": ("DEV-ПЕРЕФРАЗИРОВКИ (для подстройки)", DEV_CSV),
        "control": ("КОНТРОЛЬНЫЕ ПЕРЕФРАЗИРОВКИ (только замер)", CONTROL_CSV)}
TOP = 10
NAMES = {"hit3": "Hit@3", "p3": "P@3", "r5": "R@5", "mrr": "MRR", "ndcg5": "nDCG@5"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ids_of(results: list[SearchResult]) -> list[str]:
    return [r.id for r in results]


# ---------------------------------------------------------------------- варианты
def build_variants():
    t0 = time.perf_counter()
    full = ExpertSearch()
    t_full = time.perf_counter() - t0
    nosyn = ExpertSearch(use_synonyms=False, model=full.model)
    nomodel = ExpertSearch(use_model=False)
    ids = full.df["id"].to_numpy()
    vec = TfidfVectorizer()
    docs = vec.fit_transform(full.df["text"])

    def top(scores) -> list[str]:
        return [str(x) for x in ids[np.argsort(-np.asarray(scores, dtype=float), kind="stable")[:TOP]]]

    variants = {
        "tfidf": ("TF-IDF по словам (до)", lambda q: top((docs @ vec.transform([q]).T).toarray().ravel())),
        "bm25": ("BM25", lambda q: top(full.bm25.get_scores(stems(q)))),
    }
    if full.has_model:
        variants["embeddings"] = ("Только эмбеддинги", lambda q: top(full._sem_matrix([q])[:, 0]))
        variants["hybrid_no_synonyms"] = ("Гибрид без словаря синонимов", lambda q: ids_of(nosyn.search(q, k=TOP)))
    variants["hybrid_no_model"] = ("Гибрид без модели (словарь + BM25 + char)",
                                   lambda q: ids_of(nomodel.search(q, k=TOP)))
    variants["hybrid"] = ("Гибрид + синонимы (после)", lambda q: ids_of(full.search(q, k=TOP)))
    variants["hybrid_no_availability"] = ("Гибрид без учёта занятости (справочно)",
                                          lambda q: ids_of(full.search(q, k=TOP, consider_availability=False)))
    engines = {"full": full, "nosyn": nosyn, "nomodel": nomodel}
    return engines, variants, round(t_full, 1)


def run_set(queries, variants) -> dict:
    out = {"variants": {}, "per_query": {}}
    for key, (label, rank) in variants.items():
        rank("прогрев кешей")
        per_q, times = [], []
        for q in queries.itertuples():
            t = time.perf_counter()
            ranked = rank(q.query)
            times.append(time.perf_counter() - t)
            rel = set(q.relevant_ids)
            per_q.append({"query_id": q.query_id, **query_metrics(ranked, rel),
                          "first_relevant_rank": first_relevant_rank(ranked, rel), "top3": ranked[:3]})
        agg = aggregate(per_q)
        out["variants"][key] = {
            "label": label,
            **{m: round(agg[m], 4) for m in METRICS},
            "passed": int(sum(p["hit3"] for p in per_q)),
            "total": len(per_q),
            "avg_ms": round(1000 * float(np.mean(times)), 2),
            "ci95": {m: [round(x, 3) for x in bootstrap_ci([p[m] for p in per_q])] for m in ("hit3", "mrr")},
        }
        out["per_query"][key] = per_q
    return out


# ---------------------------------------------------------------------- разбор ошибок гибрида
def _brief(r: SearchResult, relevant: set[str]) -> dict:
    e = r.expert
    return {"rank": r.rank, "id": r.id, "relevant": r.id in relevant, "title": e["title"],
            "industry": e["industry"], "availability": e["availability"], "percent": r.match_percent,
            "score": r.score, "bm25": r.bm25, "char": r.char, "semantic": r.semantic,
            "matched": r.matched_requirements, "skills": e["skills"]}


def diagnose(engines, q) -> dict | None:
    full = engines["full"]
    rel = set(q.relevant_ids)
    results, info = full.search_with_info(q.query, k=full.n)
    first = first_relevant_rank(ids_of(results), rel)
    if first == 1:
        return None
    best = results[first - 1]
    top1 = results[0]
    hints = []
    if best.relevance >= top1.relevance:
        hints.append("по смыслу релевантный не хуже, его опустил множитель занятости")
    if info.unknown:
        hints.append("слов нет ни в одном профиле: " + ", ".join(info.unknown))
    if best.bm25 < top1.bm25:
        hints.append(f"по словам/словарю выиграл нерелевантный (bm25 {top1.bm25:.2f} против {best.bm25:.2f})")
    if best.semantic < top1.semantic:
        hints.append(f"эмбеддинги тоже ближе к нерелевантному ({top1.semantic:.2f} против {best.semantic:.2f})")
    other = {}
    for name, eng in (("без словаря", engines["nosyn"]), ("без модели", engines["nomodel"])):
        other[name] = first_relevant_rank(ids_of(eng.search(q.query, k=eng.n)), rel)
    other["без занятости"] = first_relevant_rank(
        ids_of(full.search(q.query, k=full.n, consider_availability=False)), rel)
    return {
        "query_id": q.query_id, "query": q.query, "criteria": q.criteria,
        "kind": "промах: релевантного нет в топ-3" if first > 3 else "релевантный в топ-3, но не первым",
        "first_relevant_rank": first,
        "concepts": info.concepts, "unknown_words": info.unknown,
        "corrections": [f"{a}→{b}" for a, b in info.corrections],
        "top3": [_brief(r, rel) for r in results[:3]],
        "first_relevant": _brief(best, rel),
        "rank_in_other_variants": other,
        "hints": hints,
    }


# ---------------------------------------------------------------------- вывод
def print_table(title: str, res: dict) -> None:
    print(f"\n{title}")
    head = f"  {'вариант':44s}" + "".join(f"{NAMES[m]:>8s}" for m in METRICS) + f"{'прошли':>9s}{'мс':>8s}"
    print(head)
    print("  " + "-" * (len(head) - 2))
    for v in res["variants"].values():
        row = f"  {v['label']:44s}" + "".join(f"{v[m]:8.3f}" for m in METRICS)
        print(row + f"{v['passed']:>5d}/{v['total']:<3d}{v['avg_ms']:8.1f}")
    for key in ("tfidf", "hybrid"):
        v = res["variants"][key]
        lo, hi = v["ci95"]["mrr"]
        h_lo, h_hi = v["ci95"]["hit3"]
        print(f"  95% интервал ({v['label']}): MRR {lo:.2f}–{hi:.2f}, Hit@3 {h_lo:.2f}–{h_hi:.2f}")


def print_errors(title: str, errors: list[dict]) -> None:
    print(f"\n{title}: {len(errors)}")
    for d in errors:
        print(f"\n  {d['query_id']} — {d['kind']} (первый релевантный на месте {d['first_relevant_rank']})")
        print(f"     «{d['query']}»")
        print(f"     ответ: {d['criteria']}; понятия: {', '.join(d['concepts']) or '—'}"
              + (f"; исправлено: {', '.join(d['corrections'])}" if d["corrections"] else ""))
        for t in d["top3"]:
            mark = "✓" if t["relevant"] else "✗"
            print(f"     {mark} {t['rank']}. {t['percent']:3d}% {t['id']} {t['title']} | {t['industry']} | "
                  f"{t['availability']} [bm25 {t['bm25']:.2f} char {t['char']:.2f} sem {t['semantic']:.2f}] "
                  f"совпало: {', '.join(t['matched']) or '—'}")
        b = d["first_relevant"]
        print(f"     → релевантный {b['rank']}. {b['percent']}% {b['id']} {b['title']} | {b['availability']} "
              f"[bm25 {b['bm25']:.2f} char {b['char']:.2f} sem {b['semantic']:.2f}] навыки: {b['skills']}")
        print("     место релевантного в других вариантах: "
              + ", ".join(f"{k} — {v if v else '>130'}" for k, v in d["rank_in_other_variants"].items()))
        for h in d["hints"]:
            print(f"     • {h}")


def main(out: Path = RESULTS_JSON, note: str = "", only: list[str] | None = None) -> None:
    chosen = {name: v for name, v in SETS.items() if not only or name in only}
    queries = {name: load_reference(path) for name, (_, path) in chosen.items()}
    engines, variants, load_s = build_variants()
    full = engines["full"]
    print(f"База: {full.n} экспертов (данные синтетические); модель: "
          f"{MODEL_ID if full.has_model else 'нет'}; загрузка движка {load_s} с")

    sets = {name: run_set(qs, variants) for name, qs in queries.items()}
    errors = {name: [d for q in qs.itertuples() if (d := diagnose(engines, q))] for name, qs in queries.items()}

    n_ref = len(load_reference(REFERENCE_CSV))
    noise = (f"Эталонов всего {n_ref}: один запрос = {100 / n_ref:.0f} п.п. Hit@3, интервалы широкие — "
             f"метрика шумная. Поэтому есть два набора по 20 перефразировок бытовым языком, записанных до "
             f"первого прогона: dev — для подстройки параметров, контрольный — только для замера.")
    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "data_note": "Данные синтетические (src/generate.py), имена и проекты вымышлены.",
        "experts": full.n,
        "model": MODEL_ID if full.has_model else None,
        "config": {"weights": full.cfg.weights, "weights_no_model": full.cfg.weights_no_model,
                   "availability_factors": full.cfg.availability_factors,
                   "semantic_mode": full.cfg.semantic_mode, "semantic_expand": full.cfg.semantic_expand},
        "files": {name: {"path": str(path.relative_to(ROOT)).replace("\\", "/"), "queries": len(queries[name]),
                         "sha256": sha256(path)} for name, (_, path) in chosen.items()},
        "noise_note": noise,
        "note": note,
        "engine_load_seconds": load_s,
        "sets": sets,
        "hybrid_errors": errors,
    }
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    for name, (title, _) in chosen.items():
        print_table(f"{title} ({len(queries[name])}) — «прошли» = релевантный эксперт в топ-3", sets[name])
    print(f"\n{noise}")
    for name, (title, _) in chosen.items():
        print_errors(f"ОШИБКИ ГИБРИДА: {title} (релевантный не на 1-м месте)", errors[name])
    print(f"\nСохранено: {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")


if __name__ == "__main__":
    import argparse

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=RESULTS_JSON)
    ap.add_argument("--quiet", action="store_true", help="только таблицы, без разбора ошибок")
    ap.add_argument("--note", default="", help="пояснение к прогону (сохраняется в отчёт)")
    ap.add_argument("--sets", default="", help="через запятую: reference,dev,control (по умолчанию все)")
    args = ap.parse_args()
    if args.quiet:
        print_errors = lambda *a, **k: None  # noqa: E731
    main(args.out.resolve(), args.note, [s.strip() for s in args.sets.split(",") if s.strip()] or None)
