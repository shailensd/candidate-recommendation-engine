"""Ranking methods to compare. Each takes (job_text, resume_texts) and returns
one score per resume. To test an improvement, add a function and register it."""
import math
import re
from collections import Counter
from functools import lru_cache

from engine.parser import clean_text
from engine.similarity import calculate_similarity, generate_embeddings
from ml_utils.embedding_model import load_embedding_model


@lru_cache(maxsize=None)
def _model(name):
    return load_embedding_model(name)


def bm25(job, resumes, k1=1.5, b=0.75):
    """Keyword-matching baseline (Okapi BM25)."""
    def tokens(text):
        return re.findall(r"[a-z0-9+#]+", text.lower())

    docs = [Counter(tokens(r)) for r in resumes]
    lengths = [sum(d.values()) for d in docs]
    average = sum(lengths) / len(lengths)
    scores = [0.0] * len(docs)
    for term in set(tokens(job)):
        containing = sum(1 for d in docs if term in d)
        if not containing:
            continue
        idf = math.log(1 + (len(docs) - containing + 0.5) / (containing + 0.5))
        for i, doc in enumerate(docs):
            tf = doc[term]
            scores[i] += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * lengths[i] / average))
    return scores


def minilm(job, resumes):
    """What the app does today: one embedding per cleaned resume, cosine similarity."""
    model = _model("all-MiniLM-L6-v2")
    job_embedding = generate_embeddings(model, [job])[0]
    resume_embeddings = generate_embeddings(model, [clean_text(r) for r in resumes])
    return list(calculate_similarity(job_embedding, resume_embeddings))


METHODS = {"bm25": bm25, "minilm": minilm}
