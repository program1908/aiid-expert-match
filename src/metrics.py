"""Метрики ранжирования: Hit@3, Precision@3, Recall@5, MRR, nDCG@5 (бинарная релевантность)."""
from __future__ import annotations

import numpy as np

METRICS = ("hit3", "p3", "r5", "mrr", "ndcg5")


def dcg(gains: list[int]) -> float:
    return float(sum(g / np.log2(i + 2) for i, g in enumerate(gains)))


def first_relevant_rank(ranked_ids: list[str], relevant: set[str]) -> int | None:
    return next((i + 1 for i, x in enumerate(ranked_ids) if x in relevant), None)


def query_metrics(ranked_ids: list[str], relevant: set[str]) -> dict[str, float]:
    hits = [1 if x in relevant else 0 for x in ranked_ids]
    first = first_relevant_rank(ranked_ids, relevant)
    ideal = dcg([1] * min(len(relevant), 5))
    return {
        "hit3": float(any(hits[:3])),
        "p3": sum(hits[:3]) / 3,
        "r5": sum(hits[:5]) / len(relevant) if relevant else 0.0,
        "mrr": 0.0 if first is None else 1.0 / first,
        "ndcg5": dcg(hits[:5]) / ideal if ideal else 0.0,
    }


def aggregate(per_query: list[dict[str, float]]) -> dict[str, float]:
    return {m: float(np.mean([q[m] for q in per_query])) for m in METRICS}


def bootstrap_ci(values: list[float], n: int = 2000, seed: int = 0) -> tuple[float, float]:
    """95% доверительный интервал среднего по запросам (бутстрэп): показывает, насколько метрика шумная."""
    rng = np.random.default_rng(seed)
    arr = np.asarray(values, dtype=float)
    means = rng.choice(arr, size=(n, len(arr)), replace=True).mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))
