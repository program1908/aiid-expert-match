"""Подбор параметров гибрида на DEV-наборе (data/dev_queries.csv).

Запуск:  .venv\\Scripts\\python.exe -m src.tune_weights

Подбираются: веса сигналов (сетка с шагом 0.05), длина основы при стемминге (STEM_MAX),
вес отраслевых понятий (industry_concept_weight), вес слов внутри словарных фраз (bound_term_weight)
и вес обычных слов вне словаря относительно понятий (term_unit_weight).
Цель: (MRR + nDCG@5) / 2 на dev, ранжирование как в продукте (с занятостью).
Выбор — по сглаженной цели: среднее по соседним точкам сетки весов (L1 ≤ 0.1), чтобы взять
устойчивое плато, а не случайный пик на 20 запросах.

Контрольный набор (data/paraphrase_queries.csv) здесь не читается и не используется.
Эталоны печатаются только для информации — в выборе не участвуют.
"""
from __future__ import annotations

import itertools
import sys

import numpy as np

import src.textproc as tp
from src.loader import REFERENCE_CSV, ROOT, load_reference
from src.metrics import aggregate, query_metrics
from src.search import ExpertSearch, effective_weights
from src.textproc import detect_lang

DEV_CSV = ROOT / "data" / "dev_queries.csv"
STEP = 0.05
STEM_MAX_GRID = (7, 9)
INDUSTRY_GRID = (0.25, 0.5, 1.0)
BOUND_GRID = (0.0, 0.25, 1.0)
TERM_GRID = (0.25, 0.5, 1.0)


def grid(names: list[str]) -> list[dict[str, float]]:
    steps = int(round(1 / STEP))
    out = []
    for combo in itertools.product(range(steps + 1), repeat=len(names) - 1):
        if sum(combo) <= steps:
            vals = [c * STEP for c in combo] + [(steps - sum(combo)) * STEP]
            out.append(dict(zip(names, vals)))
    return out


def evaluate(signals, rels, ids, factors, w, langs, has_model=True) -> dict[str, float]:
    """Ранжирование как в продукте: веса по языку запроса (effective_weights), с учётом занятости."""
    per_q = []
    for sig, rel, lang in zip(signals, rels, langs):
        wq = effective_weights(w, lang, has_model)
        score = sum(wq[n] * sig[n] for n in wq) * factors
        per_q.append(query_metrics(list(ids[np.argsort(-score, kind="stable")[:10]]), rel))
    m = aggregate(per_q)
    m["passed"] = int(sum(q["hit3"] for q in per_q))
    return m


def objective(m: dict) -> float:
    return (m["mrr"] + m["ndcg5"]) / 2


def best_weights(signals, rels, ids, factors, names, langs, has_model=True) -> tuple[dict, dict, float]:
    """(веса, метрики, сглаженная цель)."""
    points = grid(names)
    res = [evaluate(signals, rels, ids, factors, w, langs, has_model) for w in points]
    obj = np.array([objective(r) for r in res])
    vecs = np.array([[w[n] for n in names] for w in points])
    smooth = np.array([obj[np.abs(vecs - v).sum(axis=1) <= 0.1 + 1e-9].mean() for v in vecs])
    i = int(np.argmax(smooth + 1e-6 * obj))
    return points[i], res[i], float(smooth[i])


def main() -> None:
    dev = load_reference(DEV_CSV)
    refs = load_reference(REFERENCE_CSV)
    dev_rels = [set(r) for r in dev["relevant_ids"]]
    ref_rels = [set(r) for r in refs["relevant_ids"]]
    dev_langs = [detect_lang(q) for q in dev["query"]]
    ref_langs = [detect_lang(q) for q in refs["query"]]

    base = ExpertSearch()
    ids = base.df["id"].to_numpy()
    f = base.cfg.availability_factors
    factors = base.df["availability"].map(lambda a: f.get(a, 1.0)).to_numpy(dtype=float)
    names = ["bm25", "char", "semantic"] if base.has_model else ["bm25", "char"]
    n_combo = len(STEM_MAX_GRID) * len(INDUSTRY_GRID) * len(BOUND_GRID) * len(TERM_GRID)
    print(f"dev: {len(dev)} запросов; модель: {'да' if base.has_model else 'нет'}; комбинаций "
          f"{n_combo} × {len(grid(names))} весов\n")

    def apply(cfg, ind_w, bound_w, term_w):
        cfg.industry_concept_weight, cfg.bound_term_weight, cfg.term_unit_weight = ind_w, bound_w, term_w

    rows = []
    for stem_max in STEM_MAX_GRID:
        tp.STEM_MAX = stem_max
        tp.stem.cache_clear()
        eng = ExpertSearch(model=base.model)
        for ind_w, bound_w, term_w in itertools.product(INDUSTRY_GRID, BOUND_GRID, TERM_GRID):
            apply(eng.cfg, ind_w, bound_w, term_w)
            sig = [eng.signals(q)[1] for q in dev["query"]]
            w, m, smooth = best_weights(sig, dev_rels, ids, factors, names, dev_langs, base.has_model)
            rows.append({"stem_max": stem_max, "industry": ind_w, "bound": bound_w, "term": term_w,
                         "weights": w, "dev": m, "smooth": smooth})

    rows.sort(key=lambda r: -(r["smooth"] + 1e-6 * objective(r["dev"])))
    print(f"{'STEM':>4s} {'отрасль':>7s} {'фразы':>5s} {'слова':>5s}  {'веса':36s} {'dev прошли':>10s} "
          f"{'MRR':>6s} {'nDCG@5':>6s} {'сглаж.':>6s}")
    for r in rows[:10]:
        ws = ", ".join(f"{k} {v:.2f}" for k, v in r["weights"].items())
        d = r["dev"]
        print(f"{r['stem_max']:>4d} {r['industry']:>7.2f} {r['bound']:>5.2f} {r['term']:>5.2f}  {ws:36s} "
              f"{d['passed']:>7d}/20 {d['mrr']:6.3f} {d['ndcg5']:6.3f} {r['smooth']:6.3f}")
    with_bm25 = [r for r in rows if r["weights"].get("bm25", 0) > 0]
    if with_bm25:
        r = with_bm25[0]
        print(f"лучшая комбинация с bm25 > 0: STEM {r['stem_max']}, отрасль {r['industry']}, фразы {r['bound']}, "
              f"слова {r['term']}, веса {r['weights']} → dev {r['dev']['passed']}/20, сглаж. {r['smooth']:.3f}")
    worst = rows[-1]
    print(f"... худшая комбинация: сглаж. {worst['smooth']:.3f}")

    best = rows[0]
    tp.STEM_MAX = best["stem_max"]
    tp.stem.cache_clear()
    eng = ExpertSearch(model=base.model)
    apply(eng.cfg, best["industry"], best["bound"], best["term"])

    # веса для режима без модели — с теми же прочими параметрами
    nomodel = ExpertSearch(use_model=False)
    apply(nomodel.cfg, best["industry"], best["bound"], best["term"])
    sig_nm = [nomodel.signals(q)[1] for q in dev["query"]]
    w_nm, m_nm, _ = best_weights(sig_nm, dev_rels, ids, factors, ["bm25", "char"], dev_langs, has_model=False)

    ref_m = evaluate([eng.signals(q)[1] for q in refs["query"]], ref_rels, ids, factors, best["weights"],
                     ref_langs, eng.has_model)
    print(f"\nВЫБРАНО: STEM_MAX={best['stem_max']}, industry_concept_weight={best['industry']}, "
          f"bound_term_weight={best['bound']}, term_unit_weight={best['term']}")
    print(f"  weights          = {best['weights']}  → dev {best['dev']['passed']}/20, MRR {best['dev']['mrr']:.3f}")
    print(f"  weights_no_model = {w_nm}  → dev {m_nm['passed']}/20, MRR {m_nm['mrr']:.3f}")
    print(f"  (для информации, в выборе не участвует) эталоны: {ref_m['passed']}/{len(refs)}, MRR {ref_m['mrr']:.3f}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
