"""Ranking metrics. `ranked` is a list of resume ids, best first; `grades` maps
resume id -> relevance (0 = not a fit, 1 = partial, 2 = strong). Unlisted = 0."""
import math


def precision_at_k(ranked, grades, k=5):
    """Share of the top k that are at least a partial fit."""
    return sum(1 for r in ranked[:k] if grades.get(r, 0) >= 1) / k


def reciprocal_rank(ranked, grades):
    """1 / position of the first strong (grade 2) candidate, 0 if none."""
    for position, r in enumerate(ranked, start=1):
        if grades.get(r, 0) == 2:
            return 1 / position
    return 0.0


def ndcg_at_k(ranked, grades, k=10):
    """Rewards placing the strongest candidates highest. 1.0 = ideal order."""
    def dcg(values):
        return sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(values))

    ideal = dcg(sorted(grades.values(), reverse=True)[:k])
    return dcg([grades.get(r, 0) for r in ranked[:k]]) / ideal if ideal else 0.0
