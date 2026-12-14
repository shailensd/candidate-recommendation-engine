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


def _chunks(model, text, overlap=50):
    """Split text into overlapping windows that each fit the model's input limit."""
    size = model.max_seq_length - 2  # room for the start and end tokens
    offsets = model.tokenizer(
        text, add_special_tokens=False, return_offsets_mapping=True, verbose=False
    )["offset_mapping"]
    chunks = []
    for start in range(0, len(offsets), size - overlap):
        window = offsets[start:start + size]
        chunks.append(text[window[0][0]:window[-1][1]])
        if start + size >= len(offsets):
            break
    return chunks or [text]


def _chunked(job, resumes, combine):
    model = _model("all-MiniLM-L6-v2")
    job_embedding = generate_embeddings(model, [job])[0]
    return [
        combine(calculate_similarity(job_embedding, generate_embeddings(model, _chunks(model, clean_text(r)))))
        for r in resumes
    ]


def minilm_max(job, resumes):
    """Chunked: a resume scores as its best-matching chunk."""
    return _chunked(job, resumes, max)


def minilm_mean(job, resumes):
    """Chunked: a resume scores as the average of its chunks."""
    return _chunked(job, resumes, lambda scores: sum(scores) / len(scores))


@lru_cache(maxsize=None)
def _reranker(name):
    from sentence_transformers import CrossEncoder
    return CrossEncoder(name)


def rerank(job, resumes, top_n=20):
    """Shortlist with minilm_mean, then re-score the top_n with a cross-encoder,
    which reads the job and a resume chunk together. Downloads the model on first use."""
    scores = minilm_mean(job, resumes)
    shortlist = sorted(range(len(resumes)), key=lambda i: -scores[i])[:top_n]
    model, chunker = _reranker("cross-encoder/ms-marco-MiniLM-L-6-v2"), _model("all-MiniLM-L6-v2")
    # Candidates outside the shortlist keep their first-stage order, below everyone in it.
    final = [float(score) - 1000 for score in scores]
    for i in shortlist:
        chunk_scores = model.predict([(job, c) for c in _chunks(chunker, clean_text(resumes[i]))])
        final[i] = float(sum(chunk_scores) / len(chunk_scores))
    return final


def hybrid(job, resumes, k=60):
    """Reciprocal rank fusion of bm25 and minilm_mean. It combines ranks rather
    than raw scores, so the two scales need no normalizing and no weight tuning."""
    fused = [0.0] * len(resumes)
    for method in (bm25, minilm_mean):
        scores = method(job, resumes)
        ranked = sorted(range(len(resumes)), key=lambda i: -scores[i])
        for position, i in enumerate(ranked, start=1):
            fused[i] += 1 / (k + position)
    return fused


METHODS = {"bm25": bm25, "minilm": minilm, "minilm-max": minilm_max, "minilm-mean": minilm_mean, "rerank": rerank, "hybrid": hybrid}
