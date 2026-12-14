"""Ranking methods to compare. Each takes (job_text, resume_texts) and returns
one score per resume. To test an improvement, add a function and register it."""
from functools import lru_cache

from engine.parser import clean_text
from engine.ranking import (
    bm25_scores,
    chunk_similarities,
    hybrid_rank,
    mean_similarity,
    split_into_chunks,
)
from engine.similarity import calculate_similarity, generate_embeddings
from ml_utils.embedding_model import load_embedding_model


@lru_cache(maxsize=None)
def _model(name):
    return load_embedding_model(name)


def _embedder():
    return _model("all-MiniLM-L6-v2")


bm25 = bm25_scores


def minilm(job, resumes):
    """The original app method: one embedding per cleaned resume, cosine similarity."""
    model = _embedder()
    job_embedding = generate_embeddings(model, [job])[0]
    resume_embeddings = generate_embeddings(model, [clean_text(r) for r in resumes])
    return list(calculate_similarity(job_embedding, resume_embeddings))


def minilm_max(job, resumes):
    """Chunked: a resume scores as its best-matching chunk."""
    return [max(s) for s in chunk_similarities(_embedder(), job, resumes)]


def minilm_mean(job, resumes):
    """Chunked: a resume scores as the average of its chunks."""
    return mean_similarity(_embedder(), job, resumes)


@lru_cache(maxsize=None)
def _reranker(name):
    from sentence_transformers import CrossEncoder
    return CrossEncoder(name)


def rerank(job, resumes, top_n=20):
    """Shortlist with minilm_mean, then re-score the top_n with a cross-encoder,
    which reads the job and a resume chunk together. Downloads the model on first use."""
    scores = minilm_mean(job, resumes)
    shortlist = sorted(range(len(resumes)), key=lambda i: -scores[i])[:top_n]
    model, chunker = _reranker("cross-encoder/ms-marco-MiniLM-L-6-v2"), _embedder()
    # Candidates outside the shortlist keep their first-stage order, below everyone in it.
    final = [float(score) - 1000 for score in scores]
    for i in shortlist:
        chunk_scores = model.predict([(job, c) for c in split_into_chunks(chunker, clean_text(resumes[i]))])
        final[i] = float(sum(chunk_scores) / len(chunk_scores))
    return final


def hybrid(job, resumes):
    """What the app does now: bm25 and minilm_mean fused by rank."""
    return hybrid_rank(_embedder(), job, resumes)[0]


METHODS = {"bm25": bm25, "minilm": minilm, "minilm-max": minilm_max, "minilm-mean": minilm_mean, "rerank": rerank, "hybrid": hybrid}
